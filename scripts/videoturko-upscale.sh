#!/usr/bin/env bash
set -euo pipefail

export PATH="/opt/homebrew/bin:$PATH"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FF_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
UP_DIR="$FF_ROOT/vendor/videoturko/upscaler"

if [[ $# -lt 1 || "${1:-}" == "-h" || "${1:-}" == "--help" ]]; then
  echo "Kullanim:"
  echo "  $0 <girdi_video.mp4|avi> [cikti_4k.mp4]"
  echo ""
  echo "Varsayilan cikti (MODE=optical, LOOK=0): Temiz, notr, fotogercekci 4K 10-bit HEVC (hvc1) gercek Rec.709 (tv/bt709)."
  echo "Ortam degiskenleri:"
  echo "  MODE=optical       optical (varsayilan: saf Spline36/Lanczos + mikro netlik, plastik GAN yok)"
  echo "                     hybrid  (%55 optik + %45 kayipsiz PNG Real-ESRGAN)"
  echo "                     ai      (%100 kayipsiz PNG Real-ESRGAN x4plus)"
  echo "  TARGET_SIZE=3840x2160  (21:9 Cinemascope icin: 3840x1608)"
  echo "  CRF=13             (10-bit HEVC kalite; daha dusuk = daha yuksek bit hizi)"
  echo "  CODEC=hevc         hevc (10-bit hvc1) | prores (DaVinci Resolve ProRes 422 HQ .mov)"
  echo "  LOOK=0             (1 yapilirsa hafif kontrast + ince 35mm film grain eklenir)"
  echo "  GRAIN=3            (yalnizca LOOK=1 iken gecerli)"
  echo "  FPS=24             (varsayilan: 24)"
  exit 0
fi

SRC="$1"
if [[ ! -f "$SRC" ]]; then
  echo "HATA: Girdi videosu bulunamadi: $SRC" >&2
  exit 1
fi

STEM="$(basename "${SRC%.*}")"
OUT="${2:-$FF_ROOT/out/${STEM}-4k-clean.mp4}"
MODE="${MODE:-optical}"
TARGET_SIZE="${TARGET_SIZE:-3840x2160}"
TARGET_W="${TARGET_SIZE%x*}"
TARGET_H="${TARGET_SIZE#*x}"
CRF="${CRF:-13}"
CODEC="${CODEC:-hevc}"
LOOK="${LOOK:-0}"
GRAIN="${GRAIN:-3}"
FPS="${FPS:-24}"

mkdir -p "$(dirname "$OUT")"

# Gercek piksel seviyesi Rec.709 donusumu (MiniMax H3 pc/bt470bg -> tv/bt709; sahte HDR/plastik kontrast biter)
COLOR_NORM="scale=${TARGET_W}:${TARGET_H}:force_original_aspect_ratio=increase:flags=lanczos:out_range=tv:out_color_matrix=bt709,crop=${TARGET_W}:${TARGET_H},setsar=1"
OPTICAL_SHARP="unsharp=5:5:0.35:3:3:0.0"

LOOK_VF=""
if [[ "$LOOK" == "1" ]]; then
  LOOK_VF=",eq=contrast=1.03:saturation=1.04"
  if [[ "$GRAIN" != "0" ]]; then
    LOOK_VF="${LOOK_VF},noise=alls=${GRAIN}:allf=t+u"
  fi
fi

ACODEC="$(ffprobe -v error -select_streams a:0 -show_entries stream=codec_name -of default=nw=1:nk=1 "$SRC" 2>/dev/null || true)"
if [[ "$CODEC" == "prores" ]]; then
  AOPT=(-c:a pcm_s24le -ar 48000)
  VOPT=(-c:v prores_ks -profile:v 3 -pix_fmt yuv422p10le -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv)
else
  if [[ "$ACODEC" == "aac" ]]; then
    AOPT=(-c:a copy)
  else
    AOPT=(-c:a aac -b:a 320k -ar 48000)
  fi
  VOPT=(-c:v libx265 -crf "$CRF" -preset medium -pix_fmt yuv420p10le -tag:v hvc1 \
        -x265-params "colorprim=bt709:transfer=bt709:colormatrix=bt709:range=limited" \
        -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv)
fi

echo "=== 4K Cinema Master (${TARGET_W}x${TARGET_H}, MODE=${MODE}, CODEC=${CODEC}, LOOK=${LOOK}) ==="
echo "Girdi : $SRC"
echo "Cikti : $OUT"
T0=$(date +%s)

if [[ "$MODE" == "optical" ]]; then
  VF="${COLOR_NORM},${OPTICAL_SHARP}${LOOK_VF},fps=${FPS}"
  ffmpeg -y -v error -i "$SRC" \
    -map 0:v:0 -map '0:a:0?' \
    -vf "$VF" \
    "${VOPT[@]}" \
    "${AOPT[@]}" \
    -movflags +faststart \
    "$OUT"
else
  if [[ ! -x "$UP_DIR/realesrgan-ncnn-vulkan" ]]; then
    echo "HATA: realesrgan-ncnn-vulkan bulunamadi ($UP_DIR)." >&2
    exit 1
  fi
  TMP="$FF_ROOT/vendor/videoturko/runs/_up_4k_$$"
  mkdir -p "$TMP/in" "$TMP/out"
  trap 'rm -rf "$TMP"' EXIT

  # Kayipsiz PNG zinciri (cift JPEG sikistirmasi YOK)
  ffmpeg -y -v error -i "$SRC" "$TMP/in/frame_%04d.png"
  "$UP_DIR/realesrgan-ncnn-vulkan" -i "$TMP/in" -o "$TMP/out" -m "$UP_DIR/models" -n realesrgan-x4plus -s 4 -f png

  if [[ "$MODE" == "hybrid" ]]; then
    # %55 saf optik + %45 kayipsiz PNG AI -> plastik/mumsu dokuyu bastirir
    FC="[1:v]${COLOR_NORM},fps=${FPS},format=yuv420p10le[opt];[0:v]${COLOR_NORM},fps=${FPS},format=yuv420p10le[ai];[opt][ai]blend=all_expr='A*0.55+B*0.45'${LOOK_VF}[vout]"
    ffmpeg -y -v error -framerate "$FPS" -i "$TMP/out/frame_%04d.png" -i "$SRC" \
      -filter_complex "$FC" \
      -map "[vout]" -map '1:a:0?' \
      "${VOPT[@]}" \
      "${AOPT[@]}" \
      -movflags +faststart \
      "$OUT"
  else
    VF="${COLOR_NORM}${LOOK_VF},fps=${FPS}"
    ffmpeg -y -v error -framerate "$FPS" -i "$TMP/out/frame_%04d.png" -i "$SRC" \
      -map 0:v:0 -map '1:a:0?' \
      -vf "$VF" \
      "${VOPT[@]}" \
      "${AOPT[@]}" \
      -movflags +faststart \
      "$OUT"
  fi
fi

T1=$(date +%s)
echo "=== TAMAM ($((T1 - T0)) sn) ==="
ffprobe -v error -select_streams v:0 \
  -show_entries format=duration,size:stream=codec_name,profile,pix_fmt,width,height,r_frame_rate,color_space,color_primaries,color_transfer,color_range \
  -of default=noprint_wrappers=1 "$OUT"
