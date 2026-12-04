# Regression tests

The original 35 Python regression test modules live here. Their original
filenames and source contents are preserved. The small corresponding
`tools/test_*.py` entry points load these modules under their historical
names so existing imports, direct test-file invocations, mock targets, and
unittest discovery remain compatible.

Edit test implementations here, not the compatibility entry points.
Existing supported discovery remains:

```sh
python -m unittest discover -s tools -p 'test_*.py'
```

The old individual script paths under `tools/` also remain supported.
Do not discover both directories in the same run; this could duplicate
coverage. The compatibility entry points are the supported execution path,
not a second test suite. Existing execution authorization, workflow
conditions and validation requirements are unchanged. This relocation
is a source-only proposal until separately authorized validation.
