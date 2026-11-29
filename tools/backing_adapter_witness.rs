// SPDX-License-Identifier: GPL-3.0-or-later
// Review-only GPU adapter suffix for the exact frozen backing_retirement.rs.
// Append in that module (same private Domain/Pool/Batch scope), NOT a second
// copy of the model. No HLE callsites, startup flag or lib registration yet.
// The caller must construct the optional observer before any relevant map,
// reserve its outer batch before PHYSICAL/MAPPING, and drop batch/plan only
// after both guards. Never wait for a fence or invoke host work in this code.
// A future watch integration must report recovered MAPPING poison in all
// three acquisition paths. Typed witnesses alone do not prove stream health.

use backing_identity::Plan;
pub(crate) use backing_identity::Limits as MappingLimits;
use std::sync::{Mutex, atomic::AtomicBool};
use crate::watch::{Reading, Remapping};

// Opaque wrappers keep the receiver and plan ownership private to this module.
// The caller must retain them in an outer lexical scope; the API does not
// itself prove correct destruction ordering.
pub(crate) struct MappingBatch<T: ?Sized>(Batch<T>);
pub(crate) struct MappingPlan<T: ?Sized>(Plan<T>);

pub(crate) struct MappingObserver<T: ?Sized> {
    domain: Mutex<Domain<T>>,
    pool: Pool,
    healthy: AtomicBool,
}

impl<T: ?Sized> MappingObserver<T> {
    // Disabled is absence: no Domain, pool, Arc or lock is constructed.
    // No late enable/reset; eventual startup owner must enforce this.
    pub(crate) fn startup(enabled: bool, limits: MappingLimits, cap: usize) -> Option<Self> {
        if !enabled { return None; }
        let domain = Domain::new(true, limits, cap);
        let pool = domain.pool();
        Some(Self {
            domain: Mutex::new(domain),
            pool,
            healthy: AtomicBool::new(true),
        })
    }

    // Reserve before acquiring PHYSICAL or MAPPING, including zero credit.
    // Batch ownership is deliberately not moved into any witness/event.
    pub(crate) fn begin_outer(&self, local_cap: usize) -> MappingBatch<T> {
        MappingBatch(self.pool.begin(local_cap))
    }

    // Nonallocating sticky revocation, including recovered mapping poison.
    // Existing plans remain owning but cannot be certified current.
    // A subsequent correctly paired mutation or explicit writer-side drain
    // detaches the index into its outer receiver. A reader cannot safely
    // retire owning records; callers must arrange eventual guard-free drain.
    pub(crate) fn revoke(&self) {
        self.healthy.store(false, Ordering::Release);
    }

    fn event(&self, batch: &mut Batch<T>,
             apply: impl FnOnce(&mut Domain<T>, &mut Batch<T>) -> Result<(), WrongDomain>) {
        let mut domain = match self.domain.lock() {
            Ok(guard) => guard,
            Err(poison) => {
                self.revoke();
                poison.into_inner()
            }
        };
        // Wrong-domain receiver must not receive this domain's owners.
        // Fail closed without detaching into the wrong batch.
        if domain.check(batch).is_err() {
            self.revoke();
            return;
        }
        if !self.healthy.load(Ordering::Acquire) {
            let _ = domain.uncertain(batch);
            return;
        }
        if apply(&mut domain, batch).is_err() || domain.mirror.state() != State::Complete {
            self.revoke();
        }
        // If revocation raced with apply, retire the newly retained index
        // through the same correct, pre-reserved receiver (including zero
        // normal credit). Unknown is sticky; uncertain is idempotent.
        if !self.healthy.load(Ordering::Acquire) {
            let _ = domain.uncertain(batch);
        }
    }

    // Explicit cleanup seam for a revoked domain with no subsequent maps.
    // No host work, new guards, reset, or owner destruction here. The caller
    // must arrange a lawful eventual invocation and drop the outer batch
    // after PHYSICAL/MAPPING release; this API does not schedule that work.
    pub(crate) fn drain_revoked(&self, _witness: &Remapping, batch: &mut MappingBatch<T>) {
        if !self.healthy.load(Ordering::Acquire) {
            self.event(&mut batch.0, |_, _| Ok(()));
        }
    }

    // Construct sentinel BEFORE invalidation/effect. Keep the existing
    // writer borrowed until explicit success/refusal or conservative unwind.
    pub(crate) fn attempt<'a>(&'a self, witness: &'a Remapping,
                              batch: &'a mut MappingBatch<T>) -> MappingAttempt<'a, T> {
        let mut pending = MappingAttempt { observer: self, _witness: witness,
                                       batch: &mut batch.0, resolved: false };
        pending.observer.event(pending.batch, |domain, batch| domain.attempt(batch));
        pending
    }

    // The caller declares an EMPTY output before the mapping reader.
    // Never replace an owning plan or return one to a temporary under guard.
    // A false result means no certified observation; the outer slot may
    // still contain an owning rejected plan. Never clear or drop that plan
    // under either guard. None is not proof of an unmapped range or permission.
    // A true result is an observation at the final health check, not a lease.
    pub(crate) fn resolve_into(&self, _witness: &Reading, at: usize, len: usize,
                               out: &mut Option<MappingPlan<T>>) -> bool {
        if out.is_some() || !self.healthy.load(Ordering::Acquire) { return false; }
        let domain = match self.domain.lock() {
            Ok(guard) => guard,
            Err(_) => { self.revoke(); return false; }
        };
        if !self.healthy.load(Ordering::Acquire) { return false; }
        // No replacement; caller retains ownership outside both guards.
        *out = domain.mirror.resolve(at, len).map(MappingPlan);
        // Revocation may race even while the domain lock is held. Preserve
        // the owning output on rejection for retirement outside both guards.
        out.is_some() && self.healthy.load(Ordering::Acquire)
    }

    pub(crate) fn current(&self, _witness: &Reading, plan: &MappingPlan<T>) -> bool {
        if !self.healthy.load(Ordering::Acquire) { return false; }
        let domain = match self.domain.lock() {
            Ok(guard) => guard,
            Err(_) => { self.revoke(); return false; }
        };
        // Check health last; this is a snapshot, not immunity to revocation
        // after the observation or permission to write through the plan.
        domain.mirror.current(&plan.0) && self.healthy.load(Ordering::Acquire)
    }
}

#[must_use = "resolve individual authoritative outcome before the writer releases"]
pub(crate) struct MappingAttempt<'a, T: ?Sized> {
    observer: &'a MappingObserver<T>,
    _witness: &'a Remapping,
    batch: &'a mut Batch<T>,
    resolved: bool,
}

impl<T: ?Sized> MappingAttempt<'_, T> {
    // After actual successful authoritative insert only. Immutable extent
    // and offset must come from HLE's retained Section, not page ID count.
    pub(crate) fn inserted(mut self, at: usize, len: usize, owner: &Arc<T>,
                            offset: usize, extent: usize) {
        self.observer.event(self.batch, |domain, batch| {
            domain.insert(batch, at, len, owner, offset, extent)
        });
        self.resolved = true;
    }

    // After successful host unmap and exact authoritative whole-view removal.
    pub(crate) fn removed(mut self, at: usize, len: usize) {
        self.observer.event(self.batch, |domain, batch| domain.remove(batch, at, len));
        self.resolved = true;
    }

    // Only a proven no-topology-effect refusal; old tokens were invalidated.
    // Partial success, failed cleanup, or ambiguous return is NOT refusal.
    pub(crate) fn refused(mut self) {
        // No new topology event. If revoke raced after attempt, detach
        // through this same outer batch when observed. A later revoke
        // still requires the eventual explicit drain protocol.
        if !self.observer.healthy.load(Ordering::Acquire) {
            self.observer.event(self.batch, |_, _| Ok(()));
        }
        self.resolved = true;
    }
}

impl<T: ?Sized> Drop for MappingAttempt<'_, T> {
    fn drop(&mut self) {
        if !self.resolved {
            // Normal early return AND unwind: sticky unknown before the
            // borrowed writer can unlock. Receiver owns detached records.
            self.observer.revoke();
            self.observer.event(self.batch, |domain, batch| domain.uncertain(batch));
        }
    }
}
