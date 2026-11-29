# U02 plan

1. Inspect approved requirements and U01 interfaces; record scope before implementation.
2. Add only SQLAlchemy/Alembic and async test support with locked dependencies.
3. Define constrained models and explicit migration including ownership/immutability guards.
4. Implement engine/session lifecycle, scoped repositories, compare-and-swap and unit of work.
5. Define and execute tests with isolated actual PostgreSQL, including migration lifecycle and concurrent transactions.
6. Run regressions, coverage, lint/types; document commands, evidence and limitations; commit and stop.
