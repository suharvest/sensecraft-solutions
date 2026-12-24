# <Solution name>

What it detects, and what it publishes.

## Supported devices

See `project.yaml`. Box images are built from this repository; reCamera packages
are built from the platform repositories and commits listed there.

## Run on a box

```bash
./run.sh            # detect the board
./run.sh rk3588     # or name it
```

The first run creates the config from its example and stops. Set `source.uri` to
your camera and run it again: it downloads the models, checks their SHA-256,
prepares the vendor runtime and starts the containers.

## Check the output

```bash
python3 tests/compare_samples.py <results-dir>
```

## License

Source code: see `LICENSE`. Model licenses are listed per model in `project.yaml`.
