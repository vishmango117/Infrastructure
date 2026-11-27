Verbatim copies of upstream files from https://github.com/elie222/rakazo at the ref in `UPSTREAM_REF`
(`infra/compose/`). Do not edit them. To upgrade: fetch the same three files at the new ref, diff
against these, update `UPSTREAM_REF` and `rakazo_upstream_ref` and `rakazo_image_tag` together.
`env.images.example` is a reference only; the role renders `.env` from `templates/env.j2`.
