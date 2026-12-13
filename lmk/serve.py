"""`lmk serve` — the foreground server. launchd runs this; people run `lmk up`."""
import errno
import signal

from lmk import log
from lmk import drafts
from lmk.config import ConfigError, app_dir, build_id, config_path, fingerprint, load_config, lmk_home
from lmk.configfiles import refresh_example, seed_config
from lmk.models import DraftNotDownloaded, ModelNotDownloaded, draft_kind_for, draft_repo_for, resolve_draft, resolve_model

# launchd restarts us after a non-zero exit. Problems a restart cannot fix must
# therefore end in a CLEAN exit, or the service spins forever in the background.
EXIT_WILL_NOT_FIX_ITSELF = 0


def serve() -> int:
    seed_config(config_path())
    refresh_example(config_path())
    try:
        cfg = load_config()
    except ConfigError as e:
        log.error("LmkConfigInvalid", str(e), path=str(e.where or config_path()))
        return EXIT_WILL_NOT_FIX_ITSELF
    log.open_log_file(cfg.log_dir)
    try:
        resolved = resolve_model(cfg.model.source)
    except (ModelNotDownloaded, FileNotFoundError) as e:
        log.error("LmkModelMissing", f"{e} — run `lmk pull`, then `lmk up`")
        return EXIT_WILL_NOT_FIX_ITSELF

    draft_path, draft_kind = None, None
    if cfg.model.speculative_decoding and cfg.model.source.kind != "name":
        draft_kind = "mtp"
        try:
            draft_path = drafts.resolve(cfg.model.source, cfg.model.draft_weights, resolved.path, resolved.revision, lmk_home() / "drafts")
        except drafts.DraftProblem as e:
            log.error("LmkDraftUnusable", f"model.speculative_decoding is on, but {e}", path=str(config_path()), model=cfg.model.id,
                      draftWeights=cfg.model.draft_weights or drafts.OWN)
            return EXIT_WILL_NOT_FIX_ITSELF
        except DraftNotDownloaded as e:
            log.error("LmkDraftMissing", f"{e} — run `lmk pull`, then `lmk up`")
            return EXIT_WILL_NOT_FIX_ITSELF
    elif cfg.model.speculative_decoding:
        draft_kind = draft_kind_for(cfg.model.source, cfg.model.draft)
        if draft_repo_for(cfg.model.source, cfg.model.draft) is None:
            wanted = f" of kind {cfg.model.draft!r}" if cfg.model.draft else ""
            log.error("LmkConfigInvalid", f"model.speculative_decoding is on, but lmk has no draft model{wanted} for this model "
                      "(the model page says which drafts it has) — set it to false, change model.draft, or pick a model with a draft",
                      path=str(config_path()), model=cfg.model.id)
            return EXIT_WILL_NOT_FIX_ITSELF
        try:
            draft_path = resolve_draft(cfg.model.source, cfg.model.draft)
        except DraftNotDownloaded as e:
            log.error("LmkDraftMissing", f"{e} — run `lmk pull`, then `lmk up`")
            return EXIT_WILL_NOT_FIX_ITSELF
    from lmk.modelfit import ngram_table_on_ssd_bytes, why_it_does_not_fit

    too_big = why_it_does_not_fit(resolved.path, ngram_table=cfg.model.ngram_table)
    if too_big:
        log.error("LmkModelDoesNotFit", too_big.replace("\n  ", " "), path=str(resolved.path))
        return EXIT_WILL_NOT_FIX_ITSELF

    from lmk import projection

    vector_path = cfg.model.experimental_speed_projection
    if vector_path is not None and not vector_path.is_file():
        log.error("LmkConfigInvalid", projection.no_file(vector_path), path=str(config_path()))
        return EXIT_WILL_NOT_FIX_ITSELF

    from lmk.engine import BUFFER_CACHE_LIMIT_BYTES, MlxEngine, runtime_import_error
    from lmk.server import LmkServer

    not_importable = runtime_import_error()
    if not_importable:
        log.error("LmkRuntimeMissing", f"the model runtime (mlx-engine) is not installed: {not_importable} — "
                  "run the installer again (`make install` from a checkout, or the curl | sh line in the README)",
                  runtimeDir=str(app_dir() / ".engine" / "mlx-engine"))
        return EXIT_WILL_NOT_FIX_ITSELF

    draft_weights = (cfg.model.draft_weights or drafts.OWN) if draft_path is not None and cfg.model.source.kind != "name" else None
    table_on_ssd = ngram_table_on_ssd_bytes(resolved.path, cfg.model.ngram_table)
    log.info("LmkStarting", "loading the resident model", model=cfg.model.id, path=str(resolved.path),
             ngramTableOnSsdBytes=table_on_ssd, ngramTableSetting=cfg.model.ngram_table or "auto", ngramTableAuto=cfg.model.ngram_table_auto,
             requestedContextLength=cfg.model.context_length, build=build_id(),
             kvCacheBits=cfg.model.kv_cache_bits, kvCacheBitsAuto=cfg.model.kv_cache_bits_auto,
             speculativeDecoding=cfg.model.speculative_decoding,
             draftPath=None if draft_path is None else str(draft_path), draftKind=draft_kind,
             draftWeights=draft_weights, thinking=cfg.model.thinking,
             reasoningEffort=cfg.model.reasoning_effort,
             experimentalSpeedProjection=None if vector_path is None else str(vector_path))
    try:
        engine = MlxEngine(cfg.model.id, resolved.path, cfg.model.context_length, cache_dir=cfg.cache_dir,
                           cache_max_bytes=cfg.cache_max_bytes, repo=cfg.model.source.repo, revision=resolved.revision,
                           max_parallel=cfg.requests.max_parallel, template_kwargs=cfg.model.template_kwargs(),
                           kv_cache_bits=cfg.model.kv_cache_bits, draft_path=draft_path, draft_kind=draft_kind, draft_weights=draft_weights,
                           draft_tokens=cfg.model.draft_tokens, ngram_table_view=lmk_home() / "model-view",
                           ngram_table_on_ssd_bytes=table_on_ssd, projection_path=vector_path)
    except projection.ProjectionProblem as e:
        log.error("LmkConfigInvalid", str(e), path=str(config_path()), model=cfg.model.id)
        return EXIT_WILL_NOT_FIX_ITSELF
    projected = engine.loaded_model().experimental_speed_projection
    if projected:
        log.info("LmkProjectionLoaded", "experimental speed projection is on for every request", file=str(vector_path),
                 sha256=projected["sha256"], scale=projected["scale"], firstLayer=projected["first_layer"],
                 lastLayer=projected["last_layer"])
    try:
        # a value the template rejects (Qwen3.8 accepts exactly xhigh / medium / low for reasoning_effort; Qwen4
        # xhigh / high / low, and no effort at all next to thinking: false)
        # must stop the start with a clean exit, not the first request with a 500 — and not a restart loop
        engine.chat_format().render([{"role": "user", "content": "probe"}], None)
    except Exception as e:  # noqa: BLE001 - the template raises its own exception type
        said = " with ".join(f"model.{key}: {str(value).lower() if isinstance(value, bool) else value}" for key, value in
                             (("thinking", cfg.model.thinking), ("reasoning_effort", cfg.model.reasoning_effort)) if value is not None)
        levels, _ = engine.reasoning_effort_levels()
        takes = f" With thinking as set, model.reasoning_effort takes: {' / '.join(levels)}." if levels else ""
        log.error("LmkConfigInvalid", f"this model does not accept {said or 'its own thinking defaults'} — its chat template says: {e}{takes}",
                  path=str(config_path()), templateKwargs=cfg.model.template_kwargs())
        engine.close()
        return EXIT_WILL_NOT_FIX_ITSELF
    model = engine.loaded_model()
    if model.context_length < (model.requested_context_length or 0):
        log.warn("LmkContextLowered", "not enough memory for the requested context; using a shorter one",
                 requested=model.requested_context_length, inUse=model.context_length)
    try:
        server = LmkServer(engine, cfg.host, cfg.port, build=build_id(),
                           config_fingerprint=fingerprint(cfg, resolved.revision), requests=cfg.requests,
                           kv_cache_bits_auto=cfg.model.kv_cache_bits_auto,
                           ngram_table_auto=cfg.model.ngram_table_auto)
    except OSError as e:
        if e.errno != errno.EADDRINUSE:
            raise
        log.error("LmkPortTaken", f"{cfg.host}:{cfg.port} is already in use — `lmk up` says by whom")
        engine.close()
        return EXIT_WILL_NOT_FIX_ITSELF
    log.info("LmkReady", "serving", host=cfg.host, port=server.port, model=cfg.model.id,
             contextLength=model.context_length, maxParallel=cfg.requests.max_parallel,
             tokenBudget=engine.token_budget(), kvCacheBits=model.kv_cache_bits, kvCacheBitsAuto=cfg.model.kv_cache_bits_auto,
             speculativeDecoding=model.speculative_decoding, draftKind=model.draft_kind, draftWeights=model.draft_weights, thinking=engine.thinking_enabled(),
             reasoningEffort=engine.reasoning_effort(), bufferCacheLimitBytes=BUFFER_CACHE_LIMIT_BYTES)

    def stop(signum, _frame):  # launchd stops us with SIGTERM
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, stop)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        log.info("LmkStopping", "shutting down; flushing the prompt cache to disk")
        server.shutdown()
        engine.close()
    return 0
