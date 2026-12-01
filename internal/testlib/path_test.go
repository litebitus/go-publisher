package testlib

import (
	"fmt"
	"os"
	"path/filepath"
	"testing"

	"github.com/stretchr/testify/require"
)

func TestSharedZigCache(t *testing.T) {
	for name, runnerTemp := range map[string]string{
		"runner":   t.TempDir(),
		"fallback": "",
	} {
		t.Run(name, func(t *testing.T) {
			tmp := t.TempDir()
			t.Setenv("TMPDIR", tmp)
			t.Setenv("TMP", tmp)
			t.Setenv("TEMP", tmp)
			t.Setenv("RUNNER_TEMP", runnerTemp)
			if runnerTemp != "" {
				tmp = runnerTemp
			}

			SharedZigCache(t)

			dir := filepath.Join(tmp, "goreleaser-zig-global-cache")
			require.Equal(t, dir, os.Getenv("ZIG_GLOBAL_CACHE_DIR"))
			require.DirExists(t, dir)
		})
	}
}

type fatalRecorder struct {
	testing.TB
	fatalMessage string
}

func (recorder *fatalRecorder) Helper() {}

func (recorder *fatalRecorder) Fatalf(format string, args ...any) {
	recorder.fatalMessage = fmt.Sprintf(format, args...)
}

func TestCheckPath(t *testing.T) {
	t.Run("in path", func(t *testing.T) {
		recorder := &fatalRecorder{TB: t}
		if IsWindows() {
			CheckPath(recorder, "cmd.exe")
		} else {
			CheckPath(recorder, "echo")
		}
		require.Empty(t, recorder.fatalMessage)
	})

	t.Run("not in path fails, on CI or not", func(t *testing.T) {
		for _, ci := range []string{"false", "true"} {
			t.Setenv("CI", ci)
			recorder := &fatalRecorder{TB: t}
			CheckPath(recorder, "do-not-exist")
			require.Contains(t, recorder.fatalMessage, "do-not-exist is not in PATH")
		}
	})
}
