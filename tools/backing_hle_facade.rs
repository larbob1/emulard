
// Rust-only HLE facade. The observer is observational, never a delivery lease.
// No default enablement or HLE startup caller is supplied by this patch.
type ErasedSection = dyn Send + Sync;
static HLE_BACKING: std::sync::OnceLock<Option<MappingObserver<ErasedSection>>> =
    std::sync::OnceLock::new();

/// Explicit startup configuration; bounds count metadata, not native bytes.
pub struct BackingObservationConfig {
    pub views: usize,
    pub visits: usize,
    pub spans: usize,
    pub plans: usize,
    pub retirement_slots: usize,
}

/// Called only before any relevant HLE mapping operation. First use or
/// recovered poison without configuration irrevocably freezes Disabled.
/// An unsuccessful call cannot replace an existing observer.
pub fn configure_backing_observation(config: Option<BackingObservationConfig>) -> bool {
    if HLE_BACKING.get().is_some() { return false; }
    let observer = match config {
        None => None,
        Some(c) => {
            if [c.views, c.visits, c.spans, c.plans, c.retirement_slots].contains(&0) {
                return false;
            }
            MappingObserver::startup(true, MappingLimits {
                views: c.views, visits: c.visits, spans: c.spans, plans: c.plans,
            }, c.retirement_slots)
        }
    };
    HLE_BACKING.set(observer).is_ok()
}

/// Sticky non-owning revocation, including poison recovered by HLE/watch.
/// This never retires records while a reader or writer holds a guard.
pub fn revoke_backing_observation() {
    if let Some(observer) = HLE_BACKING.get_or_init(|| None) {
        observer.revoke();
    }
}

#[must_use = "declare before PHYSICAL and MAPPING; drop after both guards"]
pub struct BackingOuter {
    inner: Option<(&'static MappingObserver<ErasedSection>, MappingBatch<ErasedSection>)>,
}

impl BackingOuter {
    /// Reserve outside runtime guards. Absent observer: no allocation or Arc.
    pub fn begin(local_cap: usize) -> Self {
        Self { inner: HLE_BACKING.get_or_init(|| None).as_ref()
            .map(|o| (o, o.begin_outer(local_cap))) }
    }

    /// Use the already-held writer; no second mapping lock is acquired.
    pub fn attempt<'a>(&'a mut self, writer: &'a Remapping) -> BackingAttempt<'a> {
        BackingAttempt { inner: self.inner.as_mut().map(|(o, b)| o.attempt(writer, b)) }
    }

    /// After revocation, drain into this same outer owner, not the guard.
    pub fn drain_revoked(&mut self, writer: &Remapping) {
        if let Some((o, b)) = self.inner.as_mut() { o.drain_revoked(writer, b); }
    }
}

#[must_use = "resolve an authoritative mutation or conservatively revoke"]
pub struct BackingAttempt<'a> {
    inner: Option<MappingAttempt<'a, ErasedSection>>,
}

impl BackingAttempt<'_> {
    /// HLE retains the source Arc through this call; the temporary erased
    /// clone cannot be the last owner. No clone on the absent observer path.
    pub fn inserted<T: Send + Sync + 'static>(mut self, at: usize, len: usize,
        owner: &Arc<T>, offset: usize, extent: usize) {
        if let Some(pending) = self.inner.take() {
            let erased: Arc<ErasedSection> = owner.clone();
            pending.inserted(at, len, &erased, offset, extent);
        }
    }

    pub fn removed(mut self, at: usize, len: usize) {
        if let Some(pending) = self.inner.take() { pending.removed(at, len); }
    }

    pub fn refused(mut self) {
        if let Some(pending) = self.inner.take() { pending.refused(); }
    }
    // Unresolved inner attempt drops conservatively before writer release.
}
