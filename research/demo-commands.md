# Demo commands

Run from the free-tier-submission checkout. Use the local quality release below. The public preview still runs the prior release; change BASE_URL only after a separate fresh-schema deployment.

```sh
BASE_URL=http://localhost:7860
READER="demo-$(date +%s)"
```

Generate and inspect all decisions:

```sh
curl -sS -X POST "$BASE_URL/generate" -H 'Content-Type: application/json' -d '{"topic":"Venus"}'
```

Fetch twice using the same reader:

```sh
curl -sS -i "$BASE_URL/facts?topic=Venus&reader_id=$READER&age_band=9-12&limit=1"
curl -sS -i "$BASE_URL/facts?topic=Venus&reader_id=$READER&age_band=9-12&limit=1"
```

Audit a retained fact:

```sh
FACT_ID=$(curl -sS -X POST "$BASE_URL/generate" -H 'Content-Type: application/json' -d '{"topic":"Venus"}' | python3 -c 'import json,sys; print(json.load(sys.stdin)["kept"][0]["id"])')
curl -sS "$BASE_URL/audit/$FACT_ID"
```

Unknown topic, returning promptly from the catalogue:

```sh
curl -sS -i "$BASE_URL/facts?topic=zz-unlisted-demo-topic&reader_id=$READER"
```

Ambiguous topic and qualified name:

```sh
curl -sS -X POST "$BASE_URL/generate" -H 'Content-Type: application/json' -d '{"topic":"Mercury"}'
curl -sS -X POST "$BASE_URL/generate" -H 'Content-Type: application/json' -d '{"topic":"Mercury (element)"}'
```

Mercury defaults to the bundled planet. A qualified name uses source retrieval; an inaccessible or insufficient source can return empty. Automatic disambiguation is incomplete.

Administrative withdrawal changes the live catalogue for everyone. To demonstrate locally, set BASE_URL=http://localhost:7860 and configure ADMIN_TOKEN on the local API. For the hosted preview, load ADMIN_TOKEN from the ignored .env file without printing it:

```sh
export ADMIN_TOKEN="$(python3 -c 'from dotenv import dotenv_values; print(dotenv_values(".env")["ADMIN_TOKEN"])')"
curl -sS -X POST "$BASE_URL/withdraw/$FACT_ID" -H "X-Admin-Token: $ADMIN_TOKEN" -H 'Content-Type: application/json' -d '{"reason":"Withdrawn during reviewer demonstration"}'
curl -sS "$BASE_URL/audit/$FACT_ID"
```

A failed or rate-limited judge produces held results. Repeat the same generate command to resume. The video is recorded by the user.
