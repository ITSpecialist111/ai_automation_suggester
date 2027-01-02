# AI Automation Suggester 1.9.0

## Providers and models

- Integrates PR #205: **WorldRouter**, an OpenAI-compatible multi-model gateway.
- Integrates PR #207: **Atlara**, an OpenAI-compatible API for open models plus Claude, GPT and Gemini.
- Integrates PR #209: **Hopscotch**, an OpenAI-compatible model router with catalog-aware structured output.
- Integrates PR #210: **Rapid-MLX**, a keyless local OpenAI-compatible provider for Apple Silicon; set the base URL to reach the Mac from Home Assistant.
- Integrates PR #211: **TrustedRouter**, an OpenAI-compatible gateway that validates credentials at `/v1/key`.
- Integrates PR #213: **MartLLM**, an OpenAI-compatible gateway that validates credentials at `/v1/balance`.
- Integrates PR #206: optional **MiniMax-M4** model, preserving `MiniMax-M3.1-Flash` as the default and saved model IDs.
- Integrates PR #208: Atlas Cloud documentation link attribution; destination unchanged.

All new cloud providers preserve custom model IDs. Fixed-sampling OpenAI/Claude model names omit temperature on WorldRouter and the other newly integrated gateways; other models retain the configured temperature. Hopscotch's Claude catalog entry avoids the shared JSON schema that Anthropic rejects. TrustedRouter sends `X-Title: AI Automation Suggester` only to its own endpoint.

## Validation and limitations

- Automated tests include real loopback HTTP generation and storage checks for the new providers, plus configuration/options, credential-validation and model-capability regressions. No live Home Assistant instance or paid third-party inference is required for these tests; Home Assistant helpers/storage are stubbed in the test suite.
- No changes are made to the minimum Home Assistant version or to saved model selections.
- The older open reports #172 (Gemini YAML), #195 (initializing), and #179 (Claude subscription authentication) remain separate; no new evidence or approved authentication design is claimed by this release.

Thanks to the contributors of PRs #205–#211 and #213.
