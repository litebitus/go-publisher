package releaseparts

import (
	"encoding/json"
	"os"
	"path/filepath"
	"testing"

	"github.com/litebitus/go-publisher/internal/artifact"
	"github.com/litebitus/go-publisher/internal/testctx"
	"github.com/litebitus/go-publisher/pkg/config"
	"github.com/litebitus/go-publisher/pkg/context"
	"github.com/stretchr/testify/require"
)

const (
	mockTag    = "v1.2.3"
	mockCommit = "mock-commit"
)

func combineContext(t *testing.T, dist string) *context.Context {
	t.Helper()
	return testctx.WrapWithCfg(
		t.Context(),
		config.Project{Dist: dist},
		testctx.WithCurrentTag(mockTag),
		testctx.WithCommit(mockCommit),
	)
}

func writeJSONFile(t *testing.T, path string, value any) {
	t.Helper()
	content, err := json.Marshal(value)
	require.NoError(t, err)
	require.NoError(t, os.WriteFile(path, content, 0o644))
}

func writeReleasePart(t *testing.T, dist, target, tag string, partArtifacts []*artifact.Artifact) {
	t.Helper()
	partDir := filepath.Join(dist, target)
	require.NoError(t, os.MkdirAll(partDir, 0o755))
	for _, partArtifact := range partArtifacts {
		if partArtifact.Path == "" {
			partArtifact.Path = filepath.Join(partDir, partArtifact.Name)
			require.NoError(t, os.WriteFile(partArtifact.Path, []byte(partArtifact.Name), 0o644))
		}
	}
	writeJSONFile(t, filepath.Join(partDir, partMetadataFile), partRelease{Tag: tag, Commit: mockCommit})
	writeJSONFile(t, filepath.Join(partDir, partArtifactsFile), partArtifacts)
}

func TestString(t *testing.T) {
	require.NotEmpty(t, CombinePipe{}.String())
}

func TestCombineReadsEveryPartsArtifactsWithTheirExtras(t *testing.T) {
	dist := t.TempDir()
	writeReleasePart(t, dist, "mock-target-a", mockTag, []*artifact.Artifact{
		{
			Name:  "mock_a.tar.gz",
			Type:  artifact.UploadableArchive,
			Extra: artifact.Extras{artifact.ExtraBinaries: []string{"mock-binary"}},
		},
		{Name: "metadata.json", Type: artifact.Metadata},
	})
	writeReleasePart(t, dist, "mock-target-b", mockTag, []*artifact.Artifact{
		{Name: "mock_b.tar.gz", Type: artifact.UploadableArchive},
	})
	ctx := combineContext(t, dist)

	require.NoError(t, CombinePipe{}.Run(ctx))

	archives := ctx.Artifacts.Filter(artifact.ByType(artifact.UploadableArchive)).List()
	require.Len(t, archives, 2)
	require.Empty(t, ctx.Artifacts.Filter(artifact.ByType(artifact.Metadata)).List())
	for _, archive := range archives {
		if archive.Name == "mock_a.tar.gz" {
			require.Equal(t, []string{"mock-binary"}, artifact.MustExtra[[]string](*archive, artifact.ExtraBinaries))
		}
	}
}

func TestCombineRefusesADistWithNoParts(t *testing.T) {
	require.ErrorContains(
		t,
		CombinePipe{}.Run(combineContext(t, t.TempDir())),
		"holds no release parts",
	)
}

func TestCombineRefusesADirectoryThatIsNotAPart(t *testing.T) {
	dist := t.TempDir()
	require.NoError(t, os.MkdirAll(filepath.Join(dist, "mock-directory"), 0o755))
	require.ErrorContains(t, CombinePipe{}.Run(combineContext(t, dist)), "is not a release part")
}

func TestCombineRefusesAPartMadeFromAnotherTag(t *testing.T) {
	dist := t.TempDir()
	writeReleasePart(t, dist, "mock-target-a", "v0.0.1", []*artifact.Artifact{
		{Name: "mock_a.tar.gz", Type: artifact.UploadableArchive},
	})
	require.ErrorContains(t, CombinePipe{}.Run(combineContext(t, dist)), "was made from tag v0.0.1")
}

func TestCombineRefusesTwoPartsHoldingOneName(t *testing.T) {
	dist := t.TempDir()
	writeReleasePart(t, dist, "mock-target-a", mockTag, []*artifact.Artifact{
		{Name: "mock.tar.gz", Type: artifact.UploadableArchive},
	})
	writeReleasePart(t, dist, "mock-target-b", mockTag, []*artifact.Artifact{
		{Name: "mock.tar.gz", Type: artifact.UploadableArchive},
	})
	require.ErrorContains(t, CombinePipe{}.Run(combineContext(t, dist)), "both hold mock.tar.gz")
}

func TestCombineRefusesAPartListingAMissingFile(t *testing.T) {
	dist := t.TempDir()
	writeReleasePart(t, dist, "mock-target-a", mockTag, []*artifact.Artifact{
		{
			Name: "mock_a.tar.gz",
			Path: filepath.Join(dist, "mock-target-a", "mock-missing.tar.gz"),
			Type: artifact.UploadableArchive,
		},
	})
	require.ErrorContains(t, CombinePipe{}.Run(combineContext(t, dist)), "cannot be read")
}
