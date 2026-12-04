# Slice A static review vectors — not executed

Exact accepted parent schema: coordination 83351a52de1d82ff234bb7e363a4bf860f415072, blob67500aa7747fa69f5e90501ae91d5a534842f665. Claim #11 7301603512. Review-only Python text, not runnable registration. Scope: canonical bounded producer JSON grammar only. The decoder returns a syntax-checked object and never validates evidence, authorizes a launch or reads files.

## Candidate decisions for AI3 review

- Depth counts containers, root object depth 1. Each container checks limit before creation; entries check before parsing next key/value. Wire size checked before scanning, with upstream transport acquisition separately required. Single string decoding is delegated to the standard JSON parser only after bounded encoded content scan. Encoded content length excludes surrounding quotes; decoded printable ASCII length is bounded too. All decoded controls are rejected (stricter than path/ID-only requirement; v1 has no fields requiring them). Null is rejected because the closed producer v1 has no null-valued fields. Boolean literals retained for later exact field type validation, not coerced into integers. Numbers are unsigned base-10, maximum ten digits, no leading zero. Canonical byte comparison catches unsorted keys, noncanonical escapes and alternate spellings. Need exact review of these interpretations before promotion; external completion may need a separate reviewed bound/decoder.
- No filesystem/collection/work budget, index stage observation, relational schema checks, pin loading, controller/observer, external authentication, cleanup or terminal adjudication implemented. Decoder does not establish source identity or acceptance. No invocation, test, compile, import or CI run.

## Suggested future vectors (syntax only)

| Input/construction | Expected syntax result |
| --- | --- |
| `{}` | object, no receipt validity |
| `{"a":[0,true,false,"abc"]}` | object, no receipt validity |
| `{"a":1,"b":2}` vs `{"b":2,"a":1}` | first parses; second noncanonical |
| `{"a":0,"a":1}` | duplicate decoded key |
| `{"a":0,"\u0061":1}` | `duplicate_decoded_key` before second value |
| `{"a":"\u00e9"}`, `{"a":"\u0000"}`, raw non-ASCII | `decoded_nonprintable_or_nonascii` for escaped values; `nonascii_wire` for raw non-ASCII |
| `{"a":"\u0061"}` | `noncanonical_bytes` |
| canonical escaped backslash/quote strings | parse if within token limits |
| unfinished escape, unterminated string, malformed escape | reject |
| `{"a":00}`, `{"a":-1}`, `{"a":1.0}`, `{"a":1e0}`, `{"a":NaN}`, `{"a":null}` | reject |
| ten-digit unsigned integer vs eleven digits | first syntax only; second reject |
| root object containing 15 nested arrays vs 16 | first depth16; second reject |
| 1024 unique keys/array entries vs 1025 | first within count; second reject |
| 512 ASCII content bytes vs 513, encoded escape near boundary | first within token cap; second reject; review exact encoded-length interpretation |
| canonical input exactly 524288 bytes vs 524289 (other bounds valid) | first syntax only; second reject before scan |
| BOM, whitespace, trailing newline, extra bytes, trailing comma, missing colon, root array | reject |
| `{"fs_mode":true}` | syntax parse; future relational validator MUST reject bool-as-int |
| well-formed unknown fields/incorrect digests | syntax parse; future closed shape validator MUST reject |

## Boundary constructions and literal distinction (static, not executed)

- The raw JSON `{"a":"\\u0061"}` is a positive canonical syntax case: its value consists of six printable ASCII characters (a literal backslash followed by u0061), not a decoded Unicode escape.
- Wire-byte limit: a compact object with sole key a and array of 1024 quoted strings (1017 strings of 509 ASCII a characters and 7 strings of 508) is exactly 524288 bytes: 6 opening + 2 closing + 1023 commas + 2048 quotes + 521209 content bytes. Extend one 508-character string by one character for 524289 bytes; expect receipt_byte_limit, with other grammar limits unchanged.
- Encoded token limit: 256 decoded literal backslashes occupy 512 encoded content bytes; appending one ASCII a makes 513 encoded bytes, still only 257 decoded characters; expect string_token_limit.
- Depth: root object plus 15 nested arrays containing scalar zero has depth 16; 16 nested arrays has depth 17, expect depth_limit. Array entry boundary: 1024 zeros vs 1025, expect array_entry_limit for the latter.

These constructions refine the existing AI3 static review (#13 comments 7301656965 and 7301693051). They do not establish execution results, receipt acceptance or authorization.

Next: AI3 exact code-text review and proposed fixture review. Only then separate inert shape/relational slice; no tests until distinct approved execution authority and actual trusted caller scope. No source branch, workflow or runtime change. D27 HOLD, D35 scope/caller pending, native0/13 all24 open FPS unmeasured.
