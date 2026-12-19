# Privacy Policy

Last updated: 2026-12-19

## Summary

DiffKit **does not collect any user data**, does not send or transmit data to any third party, and does not make any outbound network requests.

All comparisons, JSON Patch generation, JSON Patch application, and similarity calculations run entirely in memory inside your Dify plugin runtime using only the Python standard library.

## Data processing

- **Inputs processed in memory:** The text and JSON strings you pass to DiffKit tools are processed transiently in memory to compute diffs, patches, and similarity scores, and are returned directly to the calling Dify workflow or agent.
- **Storage and retention:** The plugin itself does not persist, store, or retain your inputs or outputs to disk, databases, or external storage. Workflow run logs stored by your Dify deployment are governed by your own Dify configuration or the Dify Cloud terms.
- **Logging:** The plugin does not log the contents of user inputs.
- **Third-party sharing:** None. The plugin has no external service endpoints, no analytics, and no telemetry.

## Credentials

DiffKit requires no API keys, tokens, secrets, or account credentials.

## Contact

For privacy questions or to report an issue, open an issue in the source repository at https://github.com/Hollyhuan/dify-plugin-diffkit or contact 124025617+Hollyhuan@users.noreply.github.com.
