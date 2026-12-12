package main

import (
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

func TestSyncNeedsTheHeaderAndTheDrive(t *testing.T) {
	dir := t.TempDir()
	s := &syncer{repo: dir, workspace: dir + "/missing", pixi: "/bin/echo", releases: dir + "/releases"}
	w := httptest.NewRecorder()
	s.start(w, httptest.NewRequest(http.MethodPost, "/api/sync", nil))
	if w.Code != http.StatusForbidden {
		t.Fatalf("no header: got %d", w.Code)
	}
	r := httptest.NewRequest(http.MethodPost, "/api/sync", nil)
	r.Header.Set("X-Genome-Hub", "sync")
	w = httptest.NewRecorder()
	s.start(w, r)
	if w.Code != http.StatusConflict {
		t.Fatalf("no drive: got %d", w.Code)
	}
	w = httptest.NewRecorder()
	s.status(w, httptest.NewRequest(http.MethodGet, "/api/sync", nil))
	if !strings.Contains(w.Body.String(), `"drive":false`) {
		t.Fatalf("status: %s", w.Body.String())
	}
	w = httptest.NewRecorder()
	(&syncer{}).status(w, httptest.NewRequest(http.MethodGet, "/api/sync", nil))
	if !strings.Contains(w.Body.String(), `"available":false`) {
		t.Fatalf("unconfigured: %s", w.Body.String())
	}
}
