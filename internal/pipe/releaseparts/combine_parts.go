// Package releaseparts reads the parts `release --part` leaves in dist, so
// `release --combine` publishes them as one release.
package releaseparts

import (
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"slices"

	"github.com/caarlos0/log"
	"github.com/litebitus/go-publisher/internal/artifact"
	"github.com/litebitus/go-publisher/pkg/context"
)

const (
	partArtifactsFile = "artifacts.json"
	partMetadataFile  = "metadata.json"
)

// CombinePipe adds the artifacts of every release part in dist to the release.
type CombinePipe struct{}

func (CombinePipe) String() string { return "combining release parts" }

func (CombinePipe) Run(ctx *context.Context) error {
	partDirs, err := releasePartDirs(ctx.Config.Dist)
	if err != nil {
		return err
	}
	if len(partDirs) == 0 {
		return fmt.Errorf(
			"%s holds no release parts: run release --part for each target and put each part's directory in %s",
			ctx.Config.Dist,
			ctx.Config.Dist,
		)
	}

	uploadedByPart := map[string]string{}
	for _, partDir := range partDirs {
		if err := checkPartRelease(ctx, partDir); err != nil {
			return err
		}
		partArtifacts, err := readPartArtifacts(partDir)
		if err != nil {
			return err
		}
		for _, partArtifact := range partArtifacts {
			if partArtifact.Type == artifact.Metadata {
				continue
			}
			if _, err := os.Stat(partArtifact.Path); err != nil {
				return fmt.Errorf("release part %s lists %s, which cannot be read: %w", partDir, partArtifact.Path, err)
			}
			if slices.Contains(artifact.ReleaseUploadableTypes(), partArtifact.Type) {
				if otherPartDir, seen := uploadedByPart[partArtifact.Name]; seen {
					return fmt.Errorf("release parts %s and %s both hold %s", otherPartDir, partDir, partArtifact.Name)
				}
				uploadedByPart[partArtifact.Name] = partDir
			}
			ctx.Artifacts.Add(partArtifact)
		}
	}

	log.WithField("parts", len(partDirs)).Info("combined release parts")
	return nil
}

func releasePartDirs(dist string) ([]string, error) {
	entries, err := os.ReadDir(dist)
	if errors.Is(err, os.ErrNotExist) {
		return nil, nil
	}
	if err != nil {
		return nil, err
	}

	var partDirs []string
	for _, entry := range entries {
		if !entry.IsDir() {
			continue
		}
		partDir := filepath.Join(dist, entry.Name())
		if _, err := os.Stat(filepath.Join(partDir, partArtifactsFile)); err != nil {
			return nil, fmt.Errorf("%s is not a release part: it holds no %s", partDir, partArtifactsFile)
		}
		partDirs = append(partDirs, partDir)
	}
	return partDirs, nil
}

type partRelease struct {
	Tag    string `json:"tag"`
	Commit string `json:"commit"`
}

func checkPartRelease(ctx *context.Context, partDir string) error {
	var release partRelease
	if err := readPartJSON(partDir, partMetadataFile, &release); err != nil {
		return err
	}
	if release.Tag != ctx.Git.CurrentTag || release.Commit != ctx.Git.Commit {
		return fmt.Errorf(
			"release part %s was made from tag %s at commit %s, not tag %s at commit %s",
			partDir,
			release.Tag,
			release.Commit,
			ctx.Git.CurrentTag,
			ctx.Git.Commit,
		)
	}
	return nil
}

func readPartArtifacts(partDir string) ([]*artifact.Artifact, error) {
	var partArtifacts []*artifact.Artifact
	if err := readPartJSON(partDir, partArtifactsFile, &partArtifacts); err != nil {
		return nil, err
	}
	return partArtifacts, nil
}

func readPartJSON(partDir, name string, value any) error {
	path := filepath.Join(partDir, name)
	content, err := os.ReadFile(path)
	if err != nil {
		return fmt.Errorf("release part %s: %w", partDir, err)
	}
	if err := json.Unmarshal(content, value); err != nil {
		return fmt.Errorf("release part %s: %s: %w", partDir, name, err)
	}
	return nil
}
