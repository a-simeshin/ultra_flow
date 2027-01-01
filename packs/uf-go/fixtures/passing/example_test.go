package example

import "testing"

func TestDouble(t *testing.T) {
	if got := double(3); got != 6 {
		t.Fatalf("double(3) = %d, want 6", got)
	}
}
