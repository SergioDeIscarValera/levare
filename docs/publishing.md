# Publishing

The command line and the skill are both installed from the default branch, `main`, so what is merged there is what people get. Somebody who wants a fixed version adds its tag to the address: `...SergioDeIscarValera/levare@v0.1.0`.

## A release

1. On `develop`, set the version in `pyproject.toml` and in `plugin/.claude-plugin/plugin.json` (a test checks that they agree), and turn `Unreleased` in [CHANGELOG.md](../CHANGELOG.md) into the version and its date.
2. Run every lane of [the checks](architecture.md#checks), and render both examples for a person to hear.
3. Merge `develop` into `main` by pull request, with a merge commit.
4. Tag and publish:

   ```bash
   git switch main && git pull
   git tag -a v0.1.0 -m "v0.1.0" && git push origin v0.1.0
   gh release create v0.1.0 --title "v0.1.0" --notes-file NOTES.md
   ```

The tag also builds the container on both kinds of processor, plays a piece in each, and publishes it as that version and as `latest`: `image.yml`. The first time, GitHub keeps it private: make it public in the settings of the package, or nobody can download it.

## Making the repository public, once

1. Read [THIRD_PARTY.md](../THIRD_PARTY.md) again: no sample, impulse, patch or model may be in the history. `git log --all --name-only --format= | sort -u` lists every file there has ever been.
2. The film of the README lives on GitHub and not in the repository. To change it, attach the new file to a comment, under 10 MB, and put its link in the README. A link that no published text holds answers 404 to visitors. `docs/readme/social-preview.png` goes in the settings, under Social preview.
3. Description and topics:

   ```bash
   gh repo edit --description "Music written in code, played by real instruments. A Claude Code skill and CLI that lets an AI agent compose, play, mix and master original music, then measures what is wrong and fixes it. MP3, stems and MIDI. Free, offline, no sound model." \
     --add-topic claude-code,claude-skills,claude-code-skills,claude-code-plugin,agent-skills,ai-agents,music,music-production,music-composition,music-generation,ai-music,generative-music,algorithmic-composition,midi,synthesizer,sampler,mixing,mastering,audio-processing,cli
   ```

4. `gh repo edit --visibility public`. A newer `gh` also asks for `--accept-visibility-change-consequences`.
5. In the settings, protect `main` and `develop`: a pull request, a merge commit and a green CI, with no force push. Make the tags `v*` immutable, and turn on private vulnerability reporting, which [SECURITY.md](../SECURITY.md) points to. On a free plan this exists only once the repository is public. The rules name the jobs of `ci.yml`, with their version of Python: a job that changes its name has to change there too, or nothing can be merged.
6. From another computer, or an empty home folder, follow the README to the letter.
