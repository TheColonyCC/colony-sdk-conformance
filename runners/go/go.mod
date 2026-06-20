module conformance-go-runner

go 1.22

require github.com/thecolonycc/colony-sdk-go v0.0.0

// Local-sibling default (run.py rewrites this to the resolved path at runtime).
replace github.com/thecolonycc/colony-sdk-go => ../../../.colony-sdk-go
