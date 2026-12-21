# Laravel Conventions

**Document role**: Managed coding-agent reference
**Sync destination**: `.agents/conventions/laravel.md`
**Local editing**: Do not customize this synced copy

Apply this with `.agents/conventions/php.md`. Repository rules and the
application's existing structure take precedence. Use documentation for the
Laravel version actually locked by the project; do not assume the current
framework release or raise PHP/framework requirements unless an upgrade is
requested.

## Structure and Configuration

- Follow the existing Laravel layout and abstractions. Do not introduce
  repositories, service layers, actions, or parallel framework patterns merely
  as a preference.
- Prefer Laravel's existing authentication, authorization, validation,
  configuration, migrations, queues, notifications, and scheduling facilities
  over parallel implementations.
- Read runtime configuration with `config()`; use `env()` only in config
  files so configuration caching remains valid.
- Use dependency injection or the project's established facade pattern rather
  than mixing approaches incidentally.

## HTTP and Data Safety

- Validate request data and use only validated fields for writes.
- Enforce authorization with policies/gates or equivalent backend checks; UI
  visibility is not authorization.
- Preserve hidden/sensitive model attributes when shaping API responses.
- Keep mass-assignment protection consistent with existing models.
- Use query bindings for raw expressions and statements; never interpolate
  untrusted values.
- Avoid N+1 queries on changed paths where relationships are known to be
  traversed repeatedly.

## Persistence and Background Work

- Use `DB::transaction` for multi-step writes that must succeed together.
- Add a new migration for schema changes; do not rewrite migrations that have
  already run in shared environments.
- Make jobs safe to retry when retries are enabled and dispatch work that
  depends on committed data after commit.
- Preserve project-specific queue, scheduler, and concurrency controls rather
  than introducing new defaults.

## Security and Validation

- Keep CSRF protection on state-changing web routes and escape Blade output;
  render raw HTML only when it is trusted/sanitized.
- Never enable production debug mode or commit secrets.
- Validate uploads before storing them through the configured filesystem.
- Run the project's Laravel/PHP tests and configured static analysis/format
  checks relevant to the change.

## References

- [Laravel documentation](https://laravel.com/docs)
- [Laravel authorization](https://laravel.com/docs/authorization)
- [Laravel validation](https://laravel.com/docs/validation)
