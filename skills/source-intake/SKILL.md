# Source Intake Skill

Validate the source intake before configuration generation.

1. Accept only `file`, `database`, or `api` as the source type.
2. Require the LOB to be `mim`, `grd`, `ga`, or `rtl`.
3. Capture the source name exactly as supplied; never normalize a business identifier without confirmation.
4. For files, request the data dictionary location and format. For databases, request platform, host, port, database, and secret reference. For APIs, request base URL, authentication method, and secret reference.
5. After validation, state that configuration generation is the next stage and that it requires a later explicit approval gate before database insert.
