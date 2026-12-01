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
| `{"a":0,"\\u0061":1}` | duplicate decoded key before second value |
| `{"a":"\\u00e9"}`, `{"a":"\\u0000"}`, raw non-ASCII | reject decoded nonprintable/non-ASCII or wire non-ASCII |
| `{"a":"\\u0061"}` | noncanonical bytes |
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

Next: AI3 exact code-text review and proposed fixture review. Only then separate inert shape/relational slice; no tests until distinct approved execution authority and actual trusted caller scope. No source branch, workflow or runtime change. D27 HOLD, D35 scope/caller pending, native0/13 all24 open FPS unmeasured.
