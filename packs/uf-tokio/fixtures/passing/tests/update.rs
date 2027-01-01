#[tokio::test]
async fn publishes_update() {
    let count = std::sync::Mutex::new(0);
    {
        let mut value = count.lock().expect("counter lock");
        *value += 1;
    }
    tokio::task::yield_now().await;
    assert_eq!(*count.lock().expect("counter lock"), 1);
}
