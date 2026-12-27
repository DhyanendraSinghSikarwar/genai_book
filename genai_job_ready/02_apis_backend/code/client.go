// A Go caller of app.py with a timeout.  Run:  go run client.go
package main

import (
	"bytes"
	"fmt"
	"io"
	"net/http"
	"time"
)

func main() {
	client := &http.Client{Timeout: 70 * time.Second} // the default client never times out
	body := bytes.NewBufferString(`{"text": "Total 1.00 X"}`)
	req, err := http.NewRequest("POST", "http://127.0.0.1:8000/extract", body)
	if err != nil {
		panic(err)
	}
	req.Header.Set("Content-Type", "application/json")
	req.Header.Set("x-api-key", "dev-key")
	res, err := client.Do(req)
	if err != nil {
		panic(err)
	}
	defer res.Body.Close()
	out, _ := io.ReadAll(res.Body)
	fmt.Println(res.StatusCode, string(out))
}
