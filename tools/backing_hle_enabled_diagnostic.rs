
// Disposable integration-test access only. Do not include in a release tree.
// The opaque plan owns its spans, but exports only scalar metadata.
#[must_use = "drop outside runtime mapping guards"]
pub struct FixtureBackingPlan(MappingPlan<ErasedSection>);

impl FixtureBackingPlan {
    pub fn span_count(&self) -> usize { self.0.0.span_count() }
    pub fn extent_at(&self, i: usize) -> Option<(usize, usize, usize)> {
        self.0.0.extent_at(i)
    }
    pub fn same_owner(&self, a: usize, b: usize) -> Option<bool> {
        self.0.0.same_owner(a, b)
    }
    pub fn repeated_bytes(&self) -> bool { self.0.0.repeated_bytes() }
    pub fn current(&self) -> bool {
        let reader = crate::watch::title_memory_reading();
        HLE_BACKING.get().and_then(Option::as_ref)
            .is_some_and(|o| o.current(&reader, &self.0))
    }
}

/// Call without PHYSICAL or MAPPING already held. Owning output is declared
/// before the reader, and an unsuccessful result is dropped after unlocking.
pub fn fixture_backing_resolve(at: usize, len: usize) -> Option<FixtureBackingPlan> {
    let mut out = None;
    let ok = {
        let reader = crate::watch::title_memory_reading();
        HLE_BACKING.get().and_then(Option::as_ref)
            .is_some_and(|o| o.resolve_into(&reader, at, len, &mut out))
    };
    if ok { out.map(FixtureBackingPlan) } else { None }
}

/// Explicit quiet-domain drain; zero normal slots must suffice for the
/// one sticky emergency detach. No new map event is required.
pub fn fixture_backing_quiet_drain() -> usize {
    let mut outer = BackingOuter::begin(0);
    {
        let writer = crate::watch::title_memory_remapping();
        outer.drain_revoked(&writer);
    }
    let count = outer.inner.as_ref().map_or(0, |(_, batch)| {
        batch.0.normal.iter().map(Retired::len).sum::<usize>()
            + batch.0.emergency.as_ref().map_or(0, Retired::len)
    });
    drop(outer);
    count
}
