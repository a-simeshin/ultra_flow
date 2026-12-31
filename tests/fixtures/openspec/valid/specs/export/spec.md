## ADDED Requirements

### Requirement: Export records
The command SHALL write one line per record.

#### Scenario: Export rows
- **WHEN** two records are exported
- **THEN** the output contains two lines

#### Scenario: Empty input
- **WHEN** no records are exported
- **THEN** the output is empty
