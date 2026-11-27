# Release runbook draft

- Release: `v1.1.0`
- Labels to apply: `kind::feature`, `semver::minor`
- Contributors: @one
- Reviewers: @two

## Commands

```sh
glab mr update 7 -R https://gitlab.example/group/project --label kind::feature --label semver::minor --yes
glab mr note create 7 -R https://gitlab.example/group/project --resolvable=false --message 'Release 1.1.0'
glab mr merge 7 -R https://gitlab.example/group/project --sha cccccccccccccccccccccccccccccccccccccccc --yes
glab release create v1.1.0 --ref cccccccccccccccccccccccccccccccccccccccc --notes-file notes.md
glab api --method PUT projects/19/issues/21 --input close.json
```

Pipeline status: success for the exact head SHA.
