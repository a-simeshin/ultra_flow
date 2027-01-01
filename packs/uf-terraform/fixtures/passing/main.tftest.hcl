run "redundancy" {
  command = plan

  assert {
    condition     = output.replicas >= 2
    error_message = "At least two replicas are required."
  }
}
