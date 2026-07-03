# BA Start Step - SRS Core

This step requires:

- `core/contract.yaml`
- `core/contract-behavior.md`
- `core/behavior/srs.md`

## Step 8 - Produce SRS Source Set

Produce only the slices justified by mode and artifact gates. Use the accepted scope from the resolved backbone and user stories; do not reopen discovery after the user has approved SRS authoring.

Run backbone alignment gate before writing any artifact (see `core/behavior/srs.md`).

Mode defaults:

- `lite`: run SRS only when explicitly requested.
- `hybrid`: cover complex flows, risky validations, integrations, and delivery-critical screens.
- `formal`: emit the full SRS set.

Upstream context:

- matching intake summary
- backbone features, gates, and risks
- user stories via `paths.userstories_index` + targeted `userstory_item` files
- FRD features and business rules when FRD exists or mode requires it

### Source: srs/spec.md

Output: `paths.srs_spec`

Sections:
- Functional Requirements table (FR-{module}-NNN)
- Non-Functional Requirements (NFR-{module}-NNN)
- Business Rules (CR-VAL-NN)
- API/integration constraints when justified
- Data constraints when justified

### Source: usecases/

Output: `paths.usecases_index` + `paths.usecase_item` files + `paths.usecase_diagrams`

Consistency rules:
- each use case links to user stories and screens
- actor actions use the same terminology as user stories and FRD
- UC diagrams go in `usecases/diagrams.md`; module/system flows go in `srs/flows.md`

### Source: ascii-screen/

Output: `paths.ascii_screen_index` + `paths.ascii_screen_item` files

Before authoring UI-backed screens, apply the DESIGN.md coverage gate in `core/behavior/srs.md`. `paths.design_doc` and `paths.shared_shell_contract` must already exist (created by Lead BA during backbone) and cover the module's portals. If missing → `DESIGN_GAP` → stop, escalate to Lead BA. Module BA MUST NOT create DESIGN.md.

If the required active-menu item or schema route is absent, stop with `MENU_SCHEMA_GAP` instead of guessing a replacement path.

Behaviour Rules format gate:
- Every Behaviour Rules cell MUST describe actions in business language: navigation targets (`SCR-*`), overlay open/close, user-visible messages (`MSG-*`), field enable/disable, or visible state changes.
- MUST NOT contain: POST/GET/PUT/PATCH/DELETE, `/api/` paths, endpoint URLs, framework/router function names, or state-management calls.
- Violation: `BEHAVIOUR_FORMAT_VIOLATION`.
- Fix violations before continuing.

After screen authoring, run:

```text
python3 scripts/validate-navigation-consistency.py --design {paths.design_doc} \
  --screen-contract {ascii_screen_item_1} --screen-contract {ascii_screen_item_2} ...
```

Pass each individual `ascii-screen/*.md` file (not the index) as a separate `--screen-contract` argument.

Fix blocking navigation validator findings before continuing.

### Index Validation [BẮT BUỘC]

After writing or refreshing `paths.usecases_index` and `paths.ascii_screen_index`, immediately run:

```bash
ba-kit validate-index --index-key usecases_index --slug <slug> --date <date> --module <module> --writeback
ba-kit validate-index --index-key ascii_screen_index --slug <slug> --date <date> --module <module> --writeback
```

- PASS/WARN: continue to Step 8.1.
- FAIL: STOP. Fix index errors, re-run validator. Do not proceed to screen field contract or compile.
- NEVER skip this step.

## Hallucination Prevention Gate [BẮT BUỘC — Use Cases]

Trước khi hoàn tất usecase files, tự kiểm tra:

### Source Fidelity
- [ ] Primary actor trong UC CÓ trong backbone actor registry
- [ ] Preconditions có thể xác minh từ backbone scope
- [ ] Postconditions khớp với AC trong user stories liên kết
- [ ] Main flow steps dùng đúng terminology từ user stories và backbone

### Fabrication Detection
- [ ] Exception flows cover: validation failure, timeout, empty state, auth failure
- [ ] Mỗi exception flow có trigger condition rõ ràng
- [ ] KHÔNG thêm external system không có trong backbone (VD: "gọi API Google Maps")
- [ ] Business rule IDs (BR-*, CR-*) resolve được về backbone hoặc common-rules

### Stability Check [Optional]
```bash
python3 scripts/check-claim-stability.py --artifact {uc_file} --level module
```

Nếu phát hiện vi phạm: sửa UC TRƯỚC KHI lưu.

## Hallucination Prevention Gate [BẮT BUỘC — SRS Spec]

Trước khi hoàn tất `srs/spec.md`, tự kiểm tra:

### Source Fidelity
- [ ] Mỗi FR có `Nguồn` column với backbone ID resolve được
- [ ] Business rules (BR-*, CR-*) trace được về backbone business rules
- [ ] NFR categories có mặt trong backbone NFR inventory

### Fabrication Detection
- [ ] NFR numbers CÓ nguồn từ backbone hoặc đánh dấu `[CHƯA KIỂM]`
- [ ] KHÔNG thêm quy định/pháp lý không có trong backbone (VD: "theo NĐ13/2023")
- [ ] KHÔNG thêm ràng buộc kỹ thuật (VD: "dùng PostgreSQL", "cache Redis")

Nếu phát hiện vi phạm: sửa spec TRƯỚC KHI lưu.

## Step 8.1 - Build Normalized Screen Truth

When the module has UI-backed screens, compile `paths.screen_field_contract` as the machine-facing field contract consumed by AI tool lanes.

Source inputs:

- `paths.usecases_index` + targeted usecase files
- `paths.ascii_screen_index` + targeted screen files
- relevant portal snapshot from `paths.backbone`
- relevant FRD and user-story excerpts for traceability

`paths.screen_field_contract` must include:

- one normalized screen entry per UI-backed primary screen
- exact `Portal ID`, `Nav Schema ID`, and `Expected Active Menu Item`
- explicit field allowlist and `no_extra_fields` constraint
- required states and navigation lock
- Display / Behaviour / Validation rule slices, rule codes, and message codes
- one required ASCII coverage row per documented state
- short raw source excerpts when a rule cannot be atomized safely without loss
