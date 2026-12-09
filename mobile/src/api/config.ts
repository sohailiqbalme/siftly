// Central base URL for every mobile API call (M9, D58).
//
// Development default: the backend on the developer machine, reachable as
// 127.0.0.1 from an Android emulator or an iOS simulator. On a real phone
// 127.0.0.1 is the phone itself, so this default does NOT reach the backend
// from a physical device.
//
// Override point: change API_BASE_URL here to the machine's LAN address
// (for example "http://192.168.1.10:8000") before running on a device.
// A build-time environment mechanism is deliberately not added — that stays
// under decision D58 (TODO(supervisor): the production API base URL).
export const API_BASE_URL = "http://127.0.0.1:8000";
