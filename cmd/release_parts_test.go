package cmd

import (
	"encoding/json"
	"os"
	"path/filepath"
	"slices"
	"testing"

	"github.com/litebitus/go-publisher/internal/artifact"
	"github.com/litebitus/go-publisher/internal/testlib"
	"github.com/stretchr/testify/require"
)

var releasePartsTargets = []string{"darwin_amd64", "linux_amd64"}

func setupReleaseParts(tb testing.TB, extraConfig string) {
	tb.Helper()
	mktmp(tb)
	createFile(tb, configFileName, `version: 2
builds:
- binary: fake
  goos:
    - darwin
    - linux
  goarch:
    - amd64
archives:
- formats: [tar]
release:
  github:
    owner: mock-owner
    name: mock-repo
`+extraConfig)
	createMainGo(tb)
	goModInit(tb)
	testlib.GitInit(tb)
	testlib.GitAdd(tb)
	testlib.GitCommit(tb, "mock commit")
	testlib.GitTag(tb, "v0.0.1")
	testlib.GitRemoteAdd(tb, "git@github.com:mock-owner/mock-repo.git")
}

func runRelease(tb testing.TB, args ...string) error {
	tb.Helper()
	cmd := newReleaseCmd()
	cmd.cmd.SetArgs(append([]string{"--snapshot", "--timeout=1m", "--parallelism=2"}, args...))
	return cmd.cmd.Execute()
}

func uploadableNames(tb testing.TB, artifactsFile string) []string {
	tb.Helper()
	content, err := os.ReadFile(artifactsFile)
	require.NoError(tb, err)
	var releaseArtifacts []artifact.Artifact
	require.NoError(tb, json.Unmarshal(content, &releaseArtifacts))
	var names []string
	for _, releaseArtifact := range releaseArtifacts {
		if slices.Contains(artifact.ReleaseUploadableTypes(), releaseArtifact.Type) {
			names = append(names, releaseArtifact.Name)
		}
	}
	slices.Sort(names)
	return names
}

func TestReleaseInPartsMatchesAReleaseInOneRun(t *testing.T) {
	setupReleaseParts(t, "")

	for _, target := range releasePartsTargets {
		t.Setenv("TARGET", target)
		require.NoError(t, runRelease(t, "--part"))
		require.FileExists(t, filepath.Join("dist", target, "artifacts.json"))
	}
	require.NoError(t, runRelease(t, "--combine"))
	combinedNames := uploadableNames(t, filepath.Join("dist", "artifacts.json"))
	require.NoError(t, os.Rename("dist", "dist-combined"))

	require.NoError(t, runRelease(t))
	require.Equal(t, uploadableNames(t, filepath.Join("dist", "artifacts.json")), combinedNames)

	checksums, err := filepath.Glob(filepath.Join("dist-combined", "*_checksums.txt"))
	require.NoError(t, err)
	require.Len(t, checksums, 1)
	content, err := os.ReadFile(checksums[0])
	require.NoError(t, err)
	for _, target := range releasePartsTargets {
		require.Contains(t, string(content), target+".tar")
	}
}

func TestReleasePartBuildsOnlyItsTarget(t *testing.T) {
	setupReleaseParts(t, "")
	t.Setenv("TARGET", "linux_amd64")

	require.NoError(t, runRelease(t, "--part"))

	names := uploadableNames(t, filepath.Join("dist", "linux_amd64", "artifacts.json"))
	require.Len(t, names, 1)
	require.Contains(t, names[0], "_linux_amd64.tar")
	require.NoDirExists(t, filepath.Join("dist", "darwin_amd64"))
}

func TestReleaseCombineWithNoPartsFails(t *testing.T) {
	setupReleaseParts(t, "")
	require.ErrorContains(t, runRelease(t, "--combine"), "holds no release parts")
}

func TestReleasePartRefusesUniversalBinaries(t *testing.T) {
	setupReleaseParts(t, "universal_binaries:\n- replace: true\n")
	t.Setenv("TARGET", "darwin_amd64")
	require.ErrorIs(t, runRelease(t, "--part"), errPartUniversalBinaries)
}

func TestReleaseCombineRefusesClean(t *testing.T) {
	setupReleaseParts(t, "")
	require.ErrorContains(t, runRelease(t, "--combine", "--clean"), "none of the others can be")
}
