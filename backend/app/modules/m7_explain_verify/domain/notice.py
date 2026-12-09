"""FR-14 educational notice key (FR-14, M7-05).

The notice text is owned as the shared translatable string
`app.educationalNotice` in `packages/i18n/src/en.json` and
`packages/i18n/src/ur.json`, so Step 11 renders it on report and
assistant screens. This module only names the key; it never duplicates
the wording.
"""

from app.contracts.assistant import EDUCATIONAL_NOTICE_KEY

NOTICE_I18N_KEY = EDUCATIONAL_NOTICE_KEY
