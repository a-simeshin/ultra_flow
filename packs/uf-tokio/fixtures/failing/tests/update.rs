#[tokio::test]
async fn publishes_update() {
    let count = std::sync::Mutex::new(0);
    let value = count.lock().expect("counter lock");
    tokio::task::yield_now().await;
    assert_eq!(*value, 1);
}
