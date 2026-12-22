package main

import (
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"testing"
)

// There is no login, so only pages served from this computer's own address may read the results. A site that points
// its own name at 127.0.0.1 (DNS rebinding) shows up as a foreign Host; another site's page shows up as a foreign Origin.
func TestGuardAllowsOnlyOurOwnAddress(t *testing.T) {
	dir := t.TempDir()
	if err := os.WriteFile(filepath.Join(dir, "index.json"), []byte(`{"releases":[]}`), 0o644); err != nil {
		t.Fatal(err)
	}
	mux := http.NewServeMux()
	mux.Handle("/data/", http.StripPrefix("/data/", dataHandler(dir)))
	mux.HandleFunc("/api/ping", func(w http.ResponseWriter, _ *http.Request) { w.WriteHeader(200) })
	mux.HandleFunc("/api/sync", func(w http.ResponseWriter, _ *http.Request) { w.WriteHeader(202) })
	h := guard(8787, mux)

	for _, c := range []struct {
		method, path, host, origin string
		want                       int
	}{
		{"GET", "/data/index.json", "127.0.0.1:8787", "", 200},
		{"GET", "/data/index.json", "localhost:8787", "", 200},
		{"GET", "/data/index.json", "127.0.0.1:8787", "http://127.0.0.1:8787", 200},
		{"GET", "/api/ping", "127.0.0.1:8787", "", 200},
		{"POST", "/api/sync", "127.0.0.1:8787", "http://127.0.0.1:8787", 202},

		{"GET", "/data/index.json", "rebind.example:8787", "", 403},
		{"GET", "/data/index.json", "rebind.example:8787", "http://rebind.example:8787", 403},
		{"GET", "/data/index.json", "127.0.0.1.rebind.example:8787", "", 403},
		{"GET", "/data/index.json", "127.0.0.1:80", "", 403},
		{"GET", "/data/index.json", "127.0.0.1", "", 403},
		{"GET", "/data/index.json", "", "", 403},
		{"GET", "/api/ping", "rebind.example:8787", "", 403},
		{"GET", "/data/index.json", "127.0.0.1:8787", "https://rebind.example", 403},
		{"GET", "/data/index.json", "127.0.0.1:8787", "null", 403},
		{"POST", "/api/sync", "127.0.0.1:8787", "https://rebind.example", 403},
	} {
		r := httptest.NewRequest(c.method, "http://127.0.0.1"+c.path, nil)
		r.Host = c.host
		if c.origin != "" {
			r.Header.Set("Origin", c.origin)
		}
		w := httptest.NewRecorder()
		h.ServeHTTP(w, r)
		if w.Code != c.want {
			t.Errorf("%s %s host=%q origin=%q: got %d, want %d", c.method, c.path, c.host, c.origin, w.Code, c.want)
		}
	}
}
