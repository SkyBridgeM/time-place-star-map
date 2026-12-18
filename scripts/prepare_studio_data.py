"""Prepare and verify the real sky data before pytest collection and Studio QA."""

from pathlib import Path

from time_place_star_map import astronomy


def prepare(cache: Path) -> dict:
    last_stage = {"key": None}

    def report(event: dict) -> None:
        stage = event.get("stage")
        dataset = event.get("dataset")
        key = (stage, dataset)
        if stage == "downloading":
            downloaded = event.get("downloaded")
            total = event.get("total")
            if downloaded == 0 or (total and downloaded == total):
                pct = f" ({int(downloaded * 100 / total)}%)" if total and downloaded else ""
                print(f"[{stage}] {event.get('message')}{pct}", flush=True)
            return
        if key != last_stage["key"]:
            last_stage["key"] = key
            print(f"[{stage}] {event.get('message')}", flush=True)

    status = astronomy.prepare_data(cache, progress=report)
    print(
        f"Offline ready: {status['ready_count']}/{status['total_count']} datasets verified in {status['cache_dir']}",
        flush=True,
    )
    return status


if __name__ == "__main__":
    prepare(astronomy.cache_dir_from_config({}))
