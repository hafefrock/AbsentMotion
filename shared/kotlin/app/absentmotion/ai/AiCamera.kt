package app.absentmotion.ai

import app.absentmotion.editor.EditorState
import app.absentmotion.editor.addCamera
import app.absentmotion.model.CAMERA_MOVE_MAX_MS
import app.absentmotion.model.CAMERA_MOVE_MIN_MS
import app.absentmotion.model.CameraMove
import app.absentmotion.model.cameraMoveSpan
import app.absentmotion.model.defaultCameraId
import app.absentmotion.model.withCameraMove
import org.json.JSONObject

/** Aksi gerak_kamera: memasang gerakan kamera siap pakai (keyframe dibuat otomatis oleh aplikasi). */
internal object AiCamera {

    val NAMES = setOf("gerak_kamera")

    private const val DEFAULT_MS = 3000

    val petunjuk: String = """GERAKAN KAMERA:
- gerak_kamera {gerakan, id?, awal?, durasi?}: memasang gerakan kamera siap pakai.
  Aplikasi membuat keyframe kamera sendiri, jadi JANGAN menyusun keyframe posisi
  kamera dengan tangan untuk gerakan umum.
  - gerakan: push-in, pull-out, orbit, pan, pan-left, dolly-zoom, handheld,
    crane-up, crane-down, zoom-in, zoom-out, spiral-in, dutch, impact, drift, sway.
  - id: id layer kamera. Kosong berarti kamera pertama yang terlihat; kalau belum
    ada kamera, dibuatkan otomatis.
  - awal: milidetik, bawaan waktu sekarang. durasi: 500 sampai 10000 ms, bawaan 3000.
  - Gerakan baru pada rentang waktu yang sama menggantikan keyframe kamera lama di rentang itu.
  Pilihan: push-in/pull-out kamera maju atau mundur; pan/pan-left kamera bergeser
  kanan atau kiri; crane-up/crane-down kamera naik atau turun; zoom-in/zoom-out
  ganti lensa tanpa pindah posisi; orbit memutari objek; spiral-in memutar sambil
  mendekat; dolly-zoom efek vertigo; handheld getaran tangan halus; impact
  guncangan keras yang mereda (ledakan, benturan); dutch kamera miring; drift
  melayang pelan; sway bergoyang pelan.
  Contoh: {"aksi": "gerak_kamera", "gerakan": "push-in", "awal": 0, "durasi": 4000}
"""

    fun run(editor: EditorState, item: JSONObject): AiExtra.Outcome {
        val raw = item.optString("gerakan", "").trim().lowercase().replace('_', '-').replace(' ', '-')
        val move = CameraMove.entries.firstOrNull { it.id == raw }
            ?: throw IllegalArgumentException("Gerakan '$raw' tidak dikenal. Pilihan: " + CameraMove.entries.joinToString(", ") { it.id })
        val given = num(item, "id")?.toLong()
        var created: Long? = null
        var id: Long? = given ?: editor.scene.defaultCameraId
        if (id == null) {
            editor.addCamera()
            id = editor.selectedId?.takeIf { editor.scene.layer(it)?.kind == "camera" }
                ?: throw IllegalArgumentException("Tidak bisa membuat kamera (mungkin sedang berada di dalam grup)")
            created = id
        }
        val cameraId: Long = id
        if (editor.scene.layer(cameraId)?.kind != "camera") throw IllegalArgumentException("Layer id=$cameraId bukan kamera")
        val from = num(item, "awal")?.toInt() ?: editor.sampleMs
        val ms = (num(item, "durasi")?.toInt() ?: DEFAULT_MS).coerceIn(CAMERA_MOVE_MIN_MS, CAMERA_MOVE_MAX_MS)
        val span = editor.scene.cameraMoveSpan(cameraId, from, ms)
            ?: throw IllegalArgumentException("Rentang waktu kamera tidak valid")
        editor.edit { it.withCameraMove(cameraId, move, from, ms) }
        return AiExtra.Outcome("Gerakan kamera '${move.id}' pada kamera id=$cameraId (${span.first} sampai ${span.second} ms)", created)
    }

    private fun num(item: JSONObject, key: String): Double? {
        val raw: Any? = item.opt(key)
        return when (raw) {
            is Number -> raw.toDouble()
            is String -> raw.trim().toDoubleOrNull()
            else -> null
        }
    }
}
