Describe 'Example' {
    It 'preserves spaces and wildcard characters on the success stream' {
        & "$PSScriptRoot/../src/Example.ps1" 'two  words *' | Should -BeExactly 'two  words *'
    }
}
