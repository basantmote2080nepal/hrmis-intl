import '@testing-library/jest-dom/vitest';

import { AXIOS_INSTANCE } from '@app/contracts';

// jsdom's XHR never delivers responses for multipart (File) bodies once MSW
// intercepts them — axios' fetch adapter + MSW's fetch interception work
// end-to-end. Test environment only; browsers keep the default adapter.
AXIOS_INSTANCE.defaults.adapter = 'fetch';
