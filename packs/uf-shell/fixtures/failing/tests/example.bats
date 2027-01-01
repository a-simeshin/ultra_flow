@test "preserves spaces and wildcard characters" {
	run bash "$BATS_TEST_DIRNAME/../src/example.sh" 'two  words *'
	[ "$status" -eq 0 ]
	[ "$output" = 'two  words *' ]
}
