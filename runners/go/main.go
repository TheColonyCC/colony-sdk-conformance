// Go conformance runner.
//
// Usage: go run . <base_url> <canonical_method> <args_json>
// Prints ONE JSON line, same shape as the Python/JS runners. Canonical
// snake_case method names are dispatched explicitly below.
package main

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"os"

	colony "github.com/thecolonycc/colony-sdk-go"
)

func canonical(err error) string {
	var ae *colony.AuthError
	var nf *colony.NotFoundError
	var cf *colony.ConflictError
	var ve *colony.ValidationError
	var rl *colony.RateLimitError
	var se *colony.ServerError
	var ne *colony.NetworkError
	switch {
	case errors.As(err, &ae):
		return "AUTH"
	case errors.As(err, &nf):
		return "NOT_FOUND"
	case errors.As(err, &cf):
		return "CONFLICT"
	case errors.As(err, &ve):
		return "VALIDATION"
	case errors.As(err, &rl):
		return "RATE_LIMIT"
	case errors.As(err, &se):
		return "SERVER"
	case errors.As(err, &ne):
		return "NETWORK"
	default:
		return "API"
	}
}

func nativeName(err error) string {
	return fmt.Sprintf("%T", err)
}

func emit(v map[string]any) {
	b, _ := json.Marshal(v)
	fmt.Println(string(b))
}

func main() {
	baseURL, method, argsJSON := os.Args[1], os.Args[2], os.Args[3]
	var args []string
	_ = json.Unmarshal([]byte(argsJSON), &args)

	client := colony.NewClient("col_conformance", colony.WithBaseURL(baseURL))
	ctx := context.Background()

	var result any
	var err error
	switch method {
	case "get_post":
		result, err = client.GetPost(ctx, args[0])
	default:
		emit(map[string]any{"ok": false, "error": "UNKNOWN_METHOD", "native": method})
		return
	}

	if err != nil {
		emit(map[string]any{"ok": false, "error": canonical(err), "native": nativeName(err)})
		return
	}
	emit(map[string]any{"ok": true, "result": result})
}
