pub fn enabled(flag: bool) -> bool {
    flag == false
}

#[test]
fn respects_disabled_flag() {
    assert!(!enabled(false));
}
