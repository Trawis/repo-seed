# PHP Conventions

**Document role**: Managed coding-agent reference
**Sync destination**: `.agents/conventions/php.md`
**Local editing**: Do not customize this synced copy

Repository rules, Composer metadata, configured analyzers/formatters, and nearby
code take precedence. Laravel guidance, when selected, adds to this file.

## Compatibility and Dependencies

- Target the PHP versions declared by `composer.json`, CI, and platform
  configuration. Do not use newer syntax or APIs than the supported minimum.
- Keep framework-neutral code framework-neutral; do not raise PHP requirements
  or add a framework merely to match another project.
- Change Composer dependencies through the project's existing mechanism and
  update `composer.lock` when the repository tracks it. Do not edit `vendor/`.
- Preserve the existing PSR-4 namespace/path mapping.

## Types and Runtime Behavior

- Add `declare(strict_types=1);` only where the project already uses it; it
  changes scalar coercion behavior.
- Keep parameter, return, property, and PHPDoc contracts compatible with the
  minimum supported PHP version and existing public API.
- Use PHPDoc for information native types cannot express rather than repeating
  native declarations.
- Preserve exception causes with `$previous` when wrapping errors.

## Security

- Use prepared statements or the project's query builder; never interpolate
  untrusted values into SQL.
- Escape output for its actual context. Do not pass untrusted input to
  `unserialize`, `eval`, `include`, or shell execution.
- Use `password_hash`/`password_verify` for passwords and
  `random_bytes`/`random_int` for security-sensitive randomness.

## Validation

Use the repository's configured tests, analyzer, and formatter. `php -l` is a
useful narrow syntax check; do not raise analysis levels or reformat unrelated
files incidentally.

## References

- [PHP manual](https://www.php.net/manual/en/)
- [PER Coding Style](https://www.php-fig.org/per/coding-style/)
- [PSR-4](https://www.php-fig.org/psr/psr-4/)
