package main

// Sync (ADR-030 addendum): when the drive holding the workspace is plugged in, the dashboard offers to run
// `wgs refresh` (new knowledge, re-run, publish) and shows its progress. Only the Mac app passes -repo and
// -workspace; without them these endpoints say sync isn't available, and the public demo has no launcher at all.

import (
	"bufio"
	"encoding/json"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"sync"
	"time"
)

type syncer struct {
	repo, workspace, pixi, releases string
	mu                              sync.Mutex
	running                         bool
	started, finished               time.Time
	exit                            *int
	lines                           []string
}

func (s *syncer) logPath() string { return filepath.Join(filepath.Dir(s.releases), "logs", "refresh.log") }

func (s *syncer) available() bool { return s != nil && s.repo != "" && s.workspace != "" && s.releases != "" }

func (s *syncer) driveConnected() bool {
	st, err := os.Stat(s.workspace)
	return err == nil && st.IsDir()
}

// status: GET /api/sync
func (s *syncer) status(w http.ResponseWriter, _ *http.Request) {
	out := map[string]any{"available": s.available()}
	if s.available() {
		s.mu.Lock()
		tail := s.lines
		if len(tail) > 12 {
			tail = tail[len(tail)-12:]
		}
		out["drive"] = s.driveConnected()
		out["running"] = s.running
		out["exit"] = s.exit
		out["lines"] = tail
		if !s.started.IsZero() {
			out["started"] = s.started.UTC().Format(time.RFC3339)
		}
		if !s.finished.IsZero() {
			out["finished"] = s.finished.UTC().Format(time.RFC3339)
		}
		s.mu.Unlock()
		if b, err := os.ReadFile(filepath.Join(filepath.Dir(s.releases), "knowledge-check.json")); err == nil {
			out["check"] = json.RawMessage(b)
		}
	}
	w.Header().Set("Content-Type", "application/json")
	w.Header().Set("Cache-Control", "no-store")
	json.NewEncoder(w).Encode(out)
}

// start: POST /api/sync. A custom header is required, so no other web page can start it (a cross-site request
// with a custom header needs a CORS preflight, which this server never answers).
func (s *syncer) start(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost || r.Header.Get("X-Genome-Hub") != "sync" {
		http.Error(w, "forbidden", http.StatusForbidden)
		return
	}
	if !s.available() || !s.driveConnected() {
		http.Error(w, "the drive isn't connected", http.StatusConflict)
		return
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	if s.running {
		http.Error(w, "already running", http.StatusConflict)
		return
	}
	os.MkdirAll(filepath.Dir(s.logPath()), 0o755)
	logf, err := os.Create(s.logPath())
	if err != nil {
		http.Error(w, err.Error(), http.StatusInternalServerError)
		return
	}
	cmd := exec.Command(s.pixi, "run", "--manifest-path", filepath.Join(s.repo, "pixi.toml"), "wgs", "refresh")
	cmd.Dir = s.repo
	cmd.Env = append(os.Environ(), "PATH="+filepath.Dir(s.pixi)+":/usr/bin:/bin:/usr/sbin:/sbin", "NO_COLOR=1", "COLUMNS=100")
	pr, pw, _ := os.Pipe()
	cmd.Stdout, cmd.Stderr = pw, pw
	if err := cmd.Start(); err != nil {
		pw.Close()
		logf.Close()
		http.Error(w, err.Error(), http.StatusInternalServerError)
		return
	}
	pw.Close()
	s.running, s.started, s.finished, s.exit, s.lines = true, time.Now(), time.Time{}, nil, nil
	go func() {
		sc := bufio.NewScanner(pr)
		for sc.Scan() {
			line := sc.Text()
			logf.WriteString(line + "\n")
			if t := strings.TrimSpace(line); t != "" {
				s.mu.Lock()
				s.lines = append(s.lines, t)
				if len(s.lines) > 200 {
					s.lines = s.lines[len(s.lines)-200:]
				}
				s.mu.Unlock()
			}
		}
		code := 0
		if err := cmd.Wait(); err != nil {
			code = 1
			if ee, ok := err.(*exec.ExitError); ok {
				code = ee.ExitCode()
			}
		}
		logf.Close()
		s.mu.Lock()
		s.running, s.finished, s.exit = false, time.Now(), &code
		s.mu.Unlock()
	}()
	w.WriteHeader(http.StatusAccepted)
}
