# Changelog

## [0.1.12](https://github.com/kalynnka/arcanus/compare/v0.1.11...v0.1.12) (2026-12-21)


### Bug Fixes

* preserve item and key types when iterating relation collections ([#88](https://github.com/kalynnka/arcanus/issues/88)) ([8aa033b](https://github.com/kalynnka/arcanus/commit/8aa033b28b9da4da5e5c8e86f06c47832d132274))

## [0.1.11](https://github.com/kalynnka/arcanus/compare/v0.1.10...v0.1.11) (2026-12-18)


### Performance Improvements

* compress pagination cursors when it shortens the token ([#86](https://github.com/kalynnka/arcanus/issues/86)) ([140410a](https://github.com/kalynnka/arcanus/commit/140410a7b6fc1a910d59c804d7b96c9d79770d2c))

## [0.1.10](https://github.com/kalynnka/arcanus/compare/v0.1.9...v0.1.10) (2026-12-17)


### Bug Fixes

* generate criteria for optional Annotated fields ([#84](https://github.com/kalynnka/arcanus/issues/84)) ([c1dcca7](https://github.com/kalynnka/arcanus/commit/c1dcca77bf414b470014ab967487e582ce7c6eb3))

## [0.1.9](https://github.com/kalynnka/arcanus/compare/v0.1.8...v0.1.9) (2026-12-15)


### Bug Fixes

* support cursor pagination on Literal fields ([#82](https://github.com/kalynnka/arcanus/issues/82)) ([4be7b54](https://github.com/kalynnka/arcanus/commit/4be7b5484e718118966d8102f8f4b45d05c4389d))

## [0.1.8](https://github.com/kalynnka/arcanus/compare/v0.1.7...v0.1.8) (2026-12-08)


### Bug Fixes

* preserve generic result types when awaiting relations ([#80](https://github.com/kalynnka/arcanus/issues/80)) ([39b0bf6](https://github.com/kalynnka/arcanus/commit/39b0bf6270148fde56962d7005bfe8cd2f325a2b))

## [0.1.7](https://github.com/kalynnka/arcanus/compare/v0.1.6...v0.1.7) (2026-12-05)


### Features

* support escape and autoescape in pattern expressions ([#79](https://github.com/kalynnka/arcanus/issues/79)) ([6acdf14](https://github.com/kalynnka/arcanus/commit/6acdf149685da2967f544de0ab68896acea76701))


### Bug Fixes

* adopt ty and resolve typing diagnostics ([#78](https://github.com/kalynnka/arcanus/issues/78)) ([ca7ab24](https://github.com/kalynnka/arcanus/commit/ca7ab240a93aa6585a51c30d7f4e81001ce84a77))
* preserve partial-update semantics in absorb for parent update models ([#76](https://github.com/kalynnka/arcanus/issues/76)) ([8c42758](https://github.com/kalynnka/arcanus/commit/8c4275819f9942b5a292418c90024bcbf33578cf))

## [0.1.6](https://github.com/kalynnka/arcanus/compare/v0.1.5...v0.1.6) (2026-12-03)


### Bug Fixes

* allow generated models in type annotations ([#74](https://github.com/kalynnka/arcanus/issues/74)) ([cb5f3fd](https://github.com/kalynnka/arcanus/commit/cb5f3fde01bc219ba2a66f6d9a0b7478af91a333))

## [0.1.5](https://github.com/kalynnka/arcanus/compare/v0.1.4...v0.1.5) (2026-11-13)


### Bug Fixes

* correct field synchronization and model validation ([#72](https://github.com/kalynnka/arcanus/issues/72)) ([303f8c6](https://github.com/kalynnka/arcanus/commit/303f8c696dea731bb3cd8973815ca1a07ef346a3))

## [0.1.4](https://github.com/kalynnka/arcanus/compare/v0.1.3...v0.1.4) (2026-11-12)


### Features

* support transient transmuter fields ([#69](https://github.com/kalynnka/arcanus/issues/69)) ([edcb7d2](https://github.com/kalynnka/arcanus/commit/edcb7d24e697278aa6111865a089c675f772a58e))

## [0.1.3](https://github.com/kalynnka/arcanus/compare/v0.1.2...v0.1.3) (2026-11-05)


### Bug Fixes

* align association and materia typing contracts ([#68](https://github.com/kalynnka/arcanus/issues/68)) ([b0ce8f7](https://github.com/kalynnka/arcanus/commit/b0ce8f7190eb0ab72e0cece5fdd82e9d3643d940))
* support Python 3.11 through 3.15 and correct benchmark gating ([#64](https://github.com/kalynnka/arcanus/issues/64)) ([641cd78](https://github.com/kalynnka/arcanus/commit/641cd78782b9b0bbe7a99c7565b248eaaa5876f6))


### Performance Improvements

* reduce noop validation and SQLAlchemy conversion overhead ([#67](https://github.com/kalynnka/arcanus/issues/67)) ([a1d8991](https://github.com/kalynnka/arcanus/commit/a1d8991e7c532fcb66cb2912730217c2705caf3f))

## [0.1.2](https://github.com/kalynnka/arcanus/compare/v0.1.0...v0.1.2) (2026-10-08)


### Miscellaneous Chores

* republish 0.1.0 as 0.1.2 ([#62](https://github.com/kalynnka/arcanus/issues/62)) ([947b648](https://github.com/kalynnka/arcanus/commit/947b6487f8043eba9e5f6a0baf26cfc0d0a7371b))

## [0.1.0](https://github.com/kalynnka/arcanus/compare/v0.0.28...v0.1.0) (2026-10-08)


### ⚠ BREAKING CHANGES

* disable class-level dot access for query columns ([#59](https://github.com/kalynnka/arcanus/issues/59))

### Features

* add transmuter aliases and fix union collection mutations ([#61](https://github.com/kalynnka/arcanus/issues/61)) ([7491ef6](https://github.com/kalynnka/arcanus/commit/7491ef6c1cad7bb896cb601921fef11f93ca8204))


### Bug Fixes

* disable class-level dot access for query columns ([#59](https://github.com/kalynnka/arcanus/issues/59)) ([eb9adac](https://github.com/kalynnka/arcanus/commit/eb9adacf2829f06c6419f2eb34a093febd00adf2))

## [0.0.28](https://github.com/kalynnka/arcanus/compare/v0.0.27...v0.0.28) (2026-09-15)


### Bug Fixes

* prevent lazy loads when peeking unloaded association proxies ([#57](https://github.com/kalynnka/arcanus/issues/57)) ([cee07e7](https://github.com/kalynnka/arcanus/commit/cee07e79816612982e5b3f514f9e864b7d2f3ed9))

## [0.0.27](https://github.com/kalynnka/arcanus/compare/v0.0.26...v0.0.27) (2026-08-31)


### Bug Fixes

* append identity tiebreak to cursor orderings ([fef1f58](https://github.com/kalynnka/arcanus/commit/fef1f58abdcfc469abc9550ae7640e03343e2e26))
* compile boolean ordering comparators via typed literals ([3214bf0](https://github.com/kalynnka/arcanus/commit/3214bf044b78062a2e98353be796744d9ec03843))
* make cursor pagination lossless over nullable, tied, and boolean orderings ([#55](https://github.com/kalynnka/arcanus/issues/55)) ([e0ec599](https://github.com/kalynnka/arcanus/commit/e0ec59933fdfe70663bccbfd909a404d04b9f796))

## [0.0.26](https://github.com/kalynnka/arcanus/compare/v0.0.25...v0.0.26) (2026-08-27)


### Features

* hide exclude=True fields from criteria surfaces ([1c5f0c2](https://github.com/kalynnka/arcanus/commit/1c5f0c28f4fd07ec2a8be717b9174de717ce58e4))
* hide exclude=True fields from criteria surfaces ([#54](https://github.com/kalynnka/arcanus/issues/54)) ([cbff08a](https://github.com/kalynnka/arcanus/commit/cbff08afb6f0c64b9cd6db1130608ba8de80b466))


### Bug Fixes

* freeze association mutations ([#52](https://github.com/kalynnka/arcanus/issues/52)) ([d40b06b](https://github.com/kalynnka/arcanus/commit/d40b06bc109278521155e5ec4c359f3cdd71e401))
* preserve relationship helper typing ([0ee6a5e](https://github.com/kalynnka/arcanus/commit/0ee6a5e900aaf84d5a8f2ea4754a9ae0bf17940a))

## [0.0.25](https://github.com/kalynnka/arcanus/compare/v0.0.24...v0.0.25) (2026-06-18)


### Features

* complete CUR partial schemas with pydantic-native field flags ([#49](https://github.com/kalynnka/arcanus/issues/49)) ([40b16df](https://github.com/kalynnka/arcanus/commit/40b16df8918d1ce357e58552fb0e02c4aa06d14f))
* **sqlalchemy:** auto-sync server-assigned values to transmuters after flush ([#50](https://github.com/kalynnka/arcanus/issues/50)) ([ce162b6](https://github.com/kalynnka/arcanus/commit/ce162b661bb074d281e08f239265f601dab68012))


### Bug Fixes

* cycle-safe model_dump for bidirectional transmuters ([#51](https://github.com/kalynnka/arcanus/issues/51)) ([0fb73c7](https://github.com/kalynnka/arcanus/commit/0fb73c7802b814ff9fafa804236e468c7a9d842e))


### Documentation

* full Material for MkDocs site — usage & concepts guides ([#46](https://github.com/kalynnka/arcanus/issues/46)) ([5857bfd](https://github.com/kalynnka/arcanus/commit/5857bfdf9308caf37874892c844447d6de58969c))

## [0.0.24](https://github.com/kalynnka/arcanus/compare/v0.0.23...v0.0.24) (2026-06-10)


### Features

* first-class computed fields backed by provider expressions ([#43](https://github.com/kalynnka/arcanus/issues/43)) ([674d569](https://github.com/kalynnka/arcanus/commit/674d5692d39020dab2b3588bfb4eeba7101e44e2))

## [0.0.23](https://github.com/kalynnka/arcanus/compare/v0.0.22...v0.0.23) (2026-06-07)


### Features

* Support polymorphic transmuter result adaptation ([45c39ac](https://github.com/kalynnka/arcanus/commit/45c39acfe00b4e8ec7ae6ed4814f0a92529e630e))
