# Week7 E6 XZ Utils Root Cause Analysis

## 1. Analysis Target

- Package: XZ Utils
- Version: 5.6.1
- PURL: pkg:generic/xz@5.6.1

This case was used as a public metadata-based analysis case.
It was not a verified malicious binary analysis.

## 2. Recorded Pipeline Results

- Stage3: PASS (1 CycloneDX SBOM)
- Stage4: PASS (0 findings)
- NIS-SBOM: 78.9% (OK 15 / MISS 4 / N/A 1)
- CVE Match: NOT_APPLICABLE
- Stage5: NOT_APPLICABLE

The NIS-SBOM percentage represents metadata completeness.
It is not a malware detection score.

## 3. Root Cause Findings

### 3.1 Generic PURL Support Limitation

The CVE enrichment implementation was examined.

The current enricher maps the PyPI ecosystem to the PyPI ecosystem
identifier. Generic PURLs are not handled by the same supported
mapping path.

Consequently, the XZ package using a generic PURL was excluded
from the expected OSV lookup path.

Relevant implementation files:

- ros2_sbom/sbom/cve_enricher.py
- ros2_sbom/vulns/matcher.py

The examined matcher also has package-version matching limitations
for the supported PyPI package path.

### 3.2 NOT_APPLICABLE Status Origin

The exact code path responsible for producing the recorded
CVE status NOT_APPLICABLE could not be traced to a confirmed
implementation source.

The status must therefore be treated as an observed report value
whose generating path remains unverified.

### 3.3 Missing Reproducibility Evidence

The corresponding full pipeline artifacts were not available
to establish complete reproducibility of the recorded results.

The investigation establishes implementation limitations,
but not a fully reproduced end-to-end result.

## 4. What This Case Does Not Prove

This analysis does not prove:

- successful detection of the XZ backdoor
- successful malicious binary analysis
- absence of malicious behavior
- runtime exploitation
- a false negative against a verified malicious sample

Stage4 reporting zero findings is not proof that the package
is safe.

## 5. Conclusion

The E6 analysis identified a limitation in CVE enrichment
for the generic PURL package path.

The recorded NOT_APPLICABLE status remains unexplained
at the code-generation level, and complete pipeline
reproducibility was not established.

The case is classified as a public-case root cause analysis,
not a confirmed malware detection experiment.

## 6. Future Improvements

- Extend ecosystem and PURL type support.
- Improve generic package vulnerability lookup.
- Trace status generation paths.
- Preserve full pipeline artifacts.
- Separate metadata completeness from security detection.
- Validate results against known affected package versions
  and independently verified malicious evidence.

## 7. Source Code Verification

The implementation was checked using source code searches.

### CVE Enricher

File: ros2_sbom/sbom/cve_enricher.py

- The supported ecosystem mapping includes `pypi` mapped to `PyPI`.
- The implementation skips components belonging to unsupported ecosystems.
- The examined mapping does not include a `generic` ecosystem entry.
- Therefore, `pkg:generic/xz@5.6.1` does not enter the supported
  ecosystem lookup path through the examined mapping.

### Vulnerability Matcher

File: ros2_sbom/vulns/matcher.py

- The matcher extracts version-pinned pip package information.
- It queries OSV using the PyPI ecosystem.
- This is a separate PyPI-oriented lookup path and does not establish
  generic PURL support.

### Status Origin Search

A text search for `NOT_APPLICABLE` was conducted in:

- `ros2_sbom`
- `experiments/week6/minseo`

The search found the recorded status in the Week6 reconciliation
document and references in LLM prompts, but did not identify
the implementation that generated the E6 status.

This search was limited to the specified directories and
does not prove the status generator is absent from the entire project.

## 8. Evidence Boundary

The source code confirms the ecosystem mapping limitation
and skip behavior for unsupported ecosystems.

However, it does not independently reproduce the original E6
pipeline result or trace the generation of NOT_APPLICABLE.

The root cause conclusion is limited to the examined
implementation path.
