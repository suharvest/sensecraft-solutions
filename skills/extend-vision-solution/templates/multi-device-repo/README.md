# <Solution name>

What it detects, and what it publishes.

## Supported devices

See `project.yaml`. Box images are built from this repository; reCamera packages
are built from the platform repositories and commits listed there.

## Run on a box

Download the models as described in `models/README.md`, set the camera in
`boards/<device>/config.json`, then:

```bash
IMAGE=<registry>/<image>:<version> ./run.sh recomputer_rk3588
```

## Check the output

```bash
python3 tests/compare_samples.py <results-dir>
```

## License

Source code: see `LICENSE`. Model licenses are listed per model in `project.yaml`.
