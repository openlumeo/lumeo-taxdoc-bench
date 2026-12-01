# Environment

Recorded 2026-10-01T08:20:56Z.

| Component | Version | Source |
|---|---|---|
| macOS | 26.1 (arm64) | |
| Python | 3.9.6 | /usr/bin/python3 venv at .venv (packages: requirements.lock) |
| Tesseract | 5.5.3 | Homebrew `brew install tesseract` (5.5.3), languages: eng osd  |
| Leptonica | 1.87.0 | Homebrew dependency of tesseract |
| poppler (pdftotext, pdfinfo) | 26.04.0 | Homebrew |
| Node.js | v22.17.0 | /usr/local/bin/node |
| tsx | 4.19.2 | tools/node (npm, outside vendor/) |
| TypeScript | 5.6.3 | tools/node |

Vendor repos (unmodified):

| Repo | Pinned commit | Licence |
|---|---|---|
| column-tax/tax-calc-bench | b933af157480fa690d018a5b47020da009dbb825 | MIT |
| kyotofin/tax-doc-classifier | 3e95a77f763c6becb78472f8b2ce2f54237f9214 | Apache-2.0 |

## Decision-model providers (added 2026-10-05)

Request shape for all three is Jev's (`state`, `questions`); answers come back in Jev's shape. Client:
`src/cascade/clients.py` `DecisionModel`. Keys from env only (`PERPLEXITY_API_KEY`; `CLOUDFLARE_API_TOKEN`,
`CLOUDFLARE_ACCOUNT_ID`).

| | Perplexity pplx-decider-v1-27b | Cloudflare Clef | Cloudflare Clef-flash |
|---|---|---|---|
| Endpoint | POST https://api.perplexity.ai/v1/decisions | POST https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/@cf/cloudflare/clef | same path with `clef-flash` |
| Body `model` | `pplx-decider-v1-27b` | `clef` | `clef-flash` |
| Questions per request | 1 to 128 | 1 to 64 | 1 to 64 |
| Options per choice question | 1 to 255 (docs; schema answer text says max 255) | 2 to 255 | 2 to 255 |
| Score levels | 1 to 10 | 2 to 10 | 2 to 10 |
| Input context | under 262,144 tokens | 65,536 tokens (state truncated to fit) | 65,536 tokens (state truncated to fit) |
| Other | body up to 32 MiB; images up to 2,048 tiles of 32x32; 10 requests/s per org; 504 after ~60 s | up to 4 images (4 MiB each, 8 MiB total) | same as Clef; 9B parameters |
| Criteria / instructions | string, object or array | any JSON value | any JSON value |
| Price (input / output) | $0.04 per M / free | $0.24 per M / none listed | $0.09 per M / none listed |
| Open weights (Hugging Face) | `perplexity-ai/pplx-decider-v1-27b` @ `5117a6c7fe73b19308dc1a6b0fb529a40c2ecad4` (Apache-2.0; base Qwen/Qwen3.8-27B) | `Cloudflare/clef` @ `2f3de3dd85f379784083b0814d997ab627200f0c` (Apache-2.0) | `Cloudflare/clef-flash` @ `17f0b0ad64efb65d273590632833508766b2aae6` (Apache-2.0) |
| Docs read | quickstart, api-reference/decisions-post, getting-started/pricing | models/clef/, schema-input.json, schema-output.json, platform/pricing/ | models/clef-flash/, platform/pricing/ |

The served API models carry no revision id; the Hugging Face revisions are recorded as of 2026-10-05 and are not
guaranteed to be what the APIs serve. The Perplexity docs give no Hugging Face link; the repo was found on Hugging Face.

Cloudflare account id: read at run time from `GET https://api.cloudflare.com/client/v4/accounts` with the API token
(the token sees exactly one account) and passed as `CLOUDFLARE_ACCOUNT_ID` in the command environment only. The value
is not stored in any file or log.
