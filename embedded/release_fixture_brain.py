"""Create public synthetic evidence, then read it via the snapshot restore path."""
import hashlib
import io
import json
from contextlib import closing
from pathlib import Path
import sys

from neural_mesh.second_brain import initialize, restore
from neural_mesh.second_brain.experience import append_batch, correct_episode
from neural_mesh.second_brain.maintenance import knowledge, source, writer


def create_fixture(destination, case):
    path = destination.with_name("fixture-origin.sqlite3")
    initialize(path)
    with closing(writer(path)) as db, db:
        db.execute("INSERT INTO projects VALUES(?,?,?,?,?,?,?,?,?,?)",
                   ("nm", "123", "NeuralMesh", "public", "main", None, 0,
                    "https://example.invalid", "test", "now"))
        if case == "conflict":
            bulletin = source(db, "nm", "Nimbus seal bulletin", "private:release-bulletin", "1", "drive", "private")
            knowledge(db, "nm", bulletin, "architecture", "Nimbus seal maintenance bulletin",
                      "The current Nimbus seal bulletin specifies silicone for the Nimbus seal. "
                      "A superseded draft specified nitrile.", "documented")

    if case == "lesson":
        episode = "01234567-0123-4123-8123-0123456789ab"
        append_batch(path, [{"artifact": "105", "experience": {
            "schema": "neuralmesh-experience-v1", "id": episode, "occurredAt": 1733000000000,
            "origin": "browser", "role": "generation", "status": "rejected",
            "question": "What is the Vega calibration procedure?", "answer": "Skip the zero check.",
        }}])
        correct_episode(path, rid="01234567-0123-4123-8123-0123456789ae", episode=episode,
                        text="Vega calibration: repeat the zero check after moving the instrument.")

    payload = path.read_bytes()
    file_id = "synthetic-release-fixture"
    metadata = json.dumps({"id": file_id, "size": str(len(payload)), "trashed": False,
                           "md5Checksum": hashlib.md5(payload, usedforsecurity=False).hexdigest()}).encode()
    restore(destination, file_id=file_id, token="fixture-token",
            opener=lambda request, timeout: io.BytesIO(payload if "?alt=media" in request.full_url else metadata))
    path.unlink()


if __name__ == "__main__":
    create_fixture(Path(sys.argv[1]), sys.argv[2])
