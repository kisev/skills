# No Round by Default and Profiles

## No round by default

The review asks nothing before it runs. The OCR reviewer aliases and effort come
from the profile default and `medium`; without a profile the configured OCR model
is used as it is. The task baseline is derived from the merge request and taken
as given (`context-package.md`).

One short question is allowed only when nothing can be resolved: no profile
default and no configured OCR model, or a goal that cannot be established at
all. It names what is missing and the one proposed value. It is not a
confirmation of the baseline and not a second round. There is no
clean-versus-incremental question. Everything after the answer runs autonomously
until the chat report.

## Profiles

The global profile is `~/.reviewmatic/reviewers.json`. The local profile is
`./.reviewmatic/reviewers.json`, searched in the current directory and then the
git root; the first local file overlays the global one.

- A matching alias replaces the global entry.
- A new alias adds to the set.
- The local `default` wins over the global `default`.

Read the effective profile with:

```shell
reviewmatic profiles
```

The printed result names the sources, the default, every reviewer, and the
provider validation. The validation checks provider names with
`ocr llm providers`: a provider outside the built-in list is reported as
unknown, because custom providers are configured only in OCR's own
configuration. Do not treat an unknown provider as a rejection; do not read
`~/.opencodereview/config.json`.

## Contents

```json
{
  "default": "fast",
  "reviewers": [
    {"alias": "fast", "provider": "openai", "model": "gpt-5", "effort": "medium"},
    {"alias": "deep", "provider": "anthropic", "model": "claude-opus-5", "effort": "high"}
  ]
}
```

Only `alias`, `provider`, `model`, and `effort` are allowed. The profile never
holds secrets; a credential-looking key is rejected. When the human saves a
one-off choice, write only those four fields.

## Without a profile

When neither file exists, use OCR's configured default model as it is with
effort `medium`. Only when OCR has no configured model, ask one short question
naming the one model to run and how to change it, and offer to save it as an
alias. Several selected aliases run as parallel OCR processes; the manager
merges the results.
