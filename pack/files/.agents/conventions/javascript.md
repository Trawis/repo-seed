# JavaScript Conventions

**Document role**: Managed coding-agent reference
**Sync destination**: `.agents/conventions/javascript.md`
**Local editing**: Do not customize this synced copy

Repository rules, configured lint/format/build tools, and nearby code take
precedence. Project-specific runtime, typing, or framework guidance can add to
this file.

## Compatibility

- Use syntax and APIs supported by the project's browser/runtime targets,
  transpiler/bundler configuration, and `engines` field.
- Keep the existing module system. Do not mix CommonJS and ESM incidentally or
  add polyfills merely to use a newer API.

## Correctness

- Use strict equality except where the project deliberately uses `== null` to
  match both `null` and `undefined`.
- Treat `0`, `""`, `false`, `null`, and `undefined` distinctly when
  fallback behavior matters; use `??` rather than truthiness when appropriate.
- Use `Number.isNaN` and respect integer precision limits where numeric
  correctness matters.
- Do not mutate arguments, built-in prototypes, or shared module state unless
  that is the explicit contract.

## Async and Security

- Await or return promises and handle rejections where the work is owned.
  Parallelize independent work only when ordering is irrelevant.
- Use `AbortSignal` when the surrounding API already supports cancellation.
- Do not use `eval`, `new Function`, or string forms of timer APIs.
- In browser code, render untrusted text through escaping/`textContent`, not
  `innerHTML`; validate untrusted URLs before navigation or redirects.
- Protect object merges/lookups using untrusted keys from prototype pollution.

## Validation

Use the repository's existing package scripts, lint/format configuration, and
tests for the affected surface. Do not introduce new tooling or rules
incidentally.

## References

- [MDN JavaScript reference](https://developer.mozilla.org/en-US/docs/Web/JavaScript)
- [ESLint](https://eslint.org/docs/latest/)
