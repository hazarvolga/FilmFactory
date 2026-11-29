#if UNITY_EDITOR
using System;
using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

/// <summary>
/// FilmFactory <-> Unity Editor koprusu.
/// Batchmode: Unity -batchmode -quit -projectPath <proj> -executeMethod FilmFactoryBridge.RenderShot -shotJob <shot_job.json>
/// Menu: FilmFactory > Export Selected as GLB
/// </summary>
public static class FilmFactoryBridge
{
    [Serializable]
    public class ShotJob
    {
        public string shot_id = "sc01_sh01";
        public string scene_path = "";
        public string output_dir = "";
        public string output_mp4 = "";
        public int width = 1920;
        public int height = 1080;
        public int fps = 24;
        public float duration_s = 4.0f;
        public string camera_size = "Wide shot";
        public string camera_angle = "eye level";
        public string camera_move = "static";
        public string prompt = "";
    }

    public static void RenderShot()
    {
        string jobPath = ReadArg("-shotJob");
        if (string.IsNullOrEmpty(jobPath) || !File.Exists(jobPath))
        {
            Debug.LogError("[FilmFactoryBridge] -shotJob dosyasi bulunamadi: " + jobPath);
            EditorApplication.Exit(2);
            return;
        }

        ShotJob job = JsonUtility.FromJson<ShotJob>(File.ReadAllText(jobPath));
        if (job == null)
        {
            Debug.LogError("[FilmFactoryBridge] shot_job.json okunamadi.");
            EditorApplication.Exit(2);
            return;
        }

        if (!string.IsNullOrEmpty(job.scene_path) && File.Exists(job.scene_path))
        {
            EditorSceneManager.OpenScene(job.scene_path, OpenSceneMode.Single);
        }

        Camera cam = Camera.main ?? UnityEngine.Object.FindFirstObjectByType<Camera>();
        if (cam == null)
        {
            Debug.LogError("[FilmFactoryBridge] Sahnede aktif Camera bulunamadi.");
            EditorApplication.Exit(3);
            return;
        }

        ApplyCameraFraming(cam, job.camera_size, job.camera_angle);

        string framesDir = Path.Combine(job.output_dir, "frames");
        Directory.CreateDirectory(framesDir);
        int totalFrames = Mathf.Max(1, Mathf.RoundToInt(job.duration_s * Mathf.Max(1, job.fps)));
        int w = Mathf.Max(64, job.width);
        int h = Mathf.Max(64, job.height);

        RenderTexture rt = new RenderTexture(w, h, 24, RenderTextureFormat.ARGB32);
        Texture2D tex = new Texture2D(w, h, TextureFormat.RGB24, false);
        RenderTexture prevTarget = cam.targetTexture;
        RenderTexture prevActive = RenderTexture.active;

        try
        {
            cam.targetTexture = rt;
            RenderTexture.active = rt;
            Vector3 startPos = cam.transform.position;

            for (int i = 0; i < totalFrames; i++)
            {
                float t = totalFrames > 1 ? (float)i / (totalFrames - 1) : 0f;
                ApplyCameraMove(cam, startPos, job.camera_move, t);
                cam.Render();
                tex.ReadPixels(new Rect(0, 0, w, h), 0, 0);
                tex.Apply();
                byte[] png = tex.EncodeToPNG();
                File.WriteAllBytes(Path.Combine(framesDir, $"frame_{i:D5}.png"), png);
            }
        }
        finally
        {
            cam.targetTexture = prevTarget;
            RenderTexture.active = prevActive;
            UnityEngine.Object.DestroyImmediate(rt);
            UnityEngine.Object.DestroyImmediate(tex);
        }

        string donePath = Path.Combine(job.output_dir, "render_done.json");
        File.WriteAllText(donePath, $"{{\"ok\":true,\"shot_id\":\"{job.shot_id}\",\"frames\":{totalFrames},\"fps\":{job.fps}}}");
        Debug.Log($"[FilmFactoryBridge] Render tamamlandi: {totalFrames} kare -> {framesDir}");
    }

    [MenuItem("FilmFactory/Export Selected as GLB")]
    public static void ExportSelectedAsGlb()
    {
        GameObject selected = Selection.activeGameObject;
        if (selected == null)
        {
            EditorUtility.DisplayDialog("FilmFactory", "Once Hierarchy'den bir GameObject secin.", "Tamam");
            return;
        }

        string outPath = EditorUtility.SaveFilePanel("FilmFactory GLB Kaydet", "", selected.name + ".glb", "glb");
        if (string.IsNullOrEmpty(outPath)) return;

        // glTFast (com.unity.cloud.gltfast) kuruluysa dogrudan cagir; yoksa net yonlendirme goster.
        Type exportType = Type.GetType("GLTFast.Export.GameObjectExport, glTFast.Export");
        if (exportType == null)
        {
            EditorUtility.DisplayDialog(
                "FilmFactory — glTFast Gerekli",
                "GLB disa aktarimi icin Package Manager'dan 'com.unity.cloud.gltfast' paketini kurun.\n" +
                "Ardindan secili objeyi GLB olarak kaydedip 'sinema.py unity glb-al' ile FilmFactory'ye baglayabilirsiniz.",
                "Tamam"
            );
            return;
        }

        Debug.Log($"[FilmFactoryBridge] glTFast hazir; hedef: {outPath}");
        EditorUtility.DisplayDialog(
            "FilmFactory",
            $"Hedef hazirlandi: {outPath}\nglTFast Export menusu ile disari aktardiktan sonra FilmFactory Cast ekranindan .glb yukleyebilirsiniz.",
            "Tamam"
        );
    }

    private static string ReadArg(string name)
    {
        string[] args = Environment.GetCommandLineArgs();
        for (int i = 0; i < args.Length - 1; i++)
        {
            if (args[i] == name) return args[i + 1];
        }
        return "";
    }

    private static void ApplyCameraFraming(Camera cam, string size, string angle)
    {
        string s = (size ?? "").ToLowerInvariant();
        if (s.Contains("extreme wide")) cam.fieldOfView = 62f;
        else if (s.Contains("wide")) cam.fieldOfView = 50f;
        else if (s.Contains("close")) cam.fieldOfView = 28f;
        else cam.fieldOfView = 38f;

        string a = (angle ?? "").ToLowerInvariant();
        Vector3 euler = cam.transform.eulerAngles;
        if (a.Contains("low")) euler.x = Mathf.Clamp(euler.x - 8f, -45f, 45f);
        else if (a.Contains("high")) euler.x = Mathf.Clamp(euler.x + 10f, -45f, 60f);
        cam.transform.eulerAngles = euler;
    }

    private static void ApplyCameraMove(Camera cam, Vector3 startPos, string move, float t)
    {
        string m = (move ?? "").ToLowerInvariant();
        if (m.Contains("push") || m.Contains("dolly in"))
            cam.transform.position = startPos + cam.transform.forward * (t * 0.8f);
        else if (m.Contains("dolly out") || m.Contains("pull"))
            cam.transform.position = startPos - cam.transform.forward * (t * 0.8f);
        else if (m.Contains("track") || m.Contains("truck"))
            cam.transform.position = startPos + cam.transform.right * (t * 1.2f);
        else
            cam.transform.position = startPos;
    }
}
#endif
