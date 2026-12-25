# CLI Choice Contract

Check that subcommands sharing an enumerated option agree on valid input and clearly reject typos. A nonzero exit without the option name in its output doesn't count as validation.

Give the tool a trusted JSON spec with executable argument arrays:

```json
{
  "commands": {
    "view": ["my-cli", "view", "--demo"],
    "export": ["my-cli", "export", "--dry-run"]
  },
  "flag": "--theme",
  "accept": ["dark", "light"],
  "reject": ["ligth"]
}
```

Run `python cli_choice_contract.py choices.json` (0 pass, 1 mismatch, 2 input or execution error) or `python -m unittest -v`. Each case appends the option and value as separate arguments without a shell. Use only trusted commands in an isolated working directory with fixtures or no-write options: the checker launches them normally and does not sandbox them. It checks the exit status and diagnostic, not the rendered theme or whether work happened before rejection.

## Verify quiet mode and machine-readable output

An alternative spec checks the output of exact, trusted commands:

```json
{
  "output_cases": {
    "quiet": {"argv": ["my-cli", "--quiet"], "stdout": "", "stderr": ""},
    "csv": {"argv": ["my-cli", "--csv"], "stdout": "name,bytes\n", "stderr": ""}
  }
}
```

Run with the same command. The exit expectation defaults to 0. Omit a stream if it should not be checked; an empty string requires complete silence, including no whitespace. Captures are UTF-8 text with line endings normalized by Python. The check reports channel and length without echoing captured content. Use a disposable fixture if the command normally changes a file.

## Check that help actually lists a supported option

Use `stdout_options` inside an output case to check declarations without
snapshotting the whole help page:

```json
{"output_cases":{"export-help":{"argv":["my-cli","export","--help"],"stdout_options":["-c","--ckpt"]}}}
```

This supports conventional plain-text option rows such as
`-c FILE, --ckpt FILE  Checkpoint to load`. Similar names, usage strings and
prose mentions are not declarations. It does not parse every help layout or
prove that a listed option works. The regression test models a two-stage
argparse setup that accepts the flag but exits on help before registering it;
it runs no ONNX or QAT code.

## Check the actual newline bytes emitted by a formatter

Use `stdout_eol` with `LF`, `CRLF` or `CR`. The command must emit at least one
line ending, and every ending must match; mixed output fails. Other `stdout`
expectations in the same case still compare normalized text as before.

```json
{
  "output_cases": {
    "format-lf": {
      "argv": ["bicep", "format", "--newline-kind", "LF", "--stdout", "sample.bicep"],
      "stdout_eol": "LF"
    },
    "format-crlf": {
      "argv": ["bicep", "format", "--newline-kind", "CRLF", "--stdout", "sample.bicep"],
      "stdout_eol": "CRLF"
    }
  }
}
```

Point the commands at a trusted Bicep binary and a local fixture with at least
two lines. The official Windows Bicep 0.43.8 rejects the retired `--newline`
flag from [tamp-bicep #19](https://github.com/tamp-build/tamp-bicep/issues/19);
the replacement produces the requested bytes with `--stdout`. This checks
the formatter output, not that the wrapper emits the corrected argument.
