pub fn enabled(flag: bool) -> bool {
    flag
}

#[test]
fn respects_disabled_flag() {
    assert!(!enabled(false));
}
