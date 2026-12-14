# System packages for the hosted beta (see .replit).
# ffmpeg-full: libx264 and AAC for export, every filter export uses (zoompan, xfade, gblur,
# lut3d, loudnorm, atempo ...) and vid.stab for Stabilise (without it stable.py's numpy path
# is used). drawtext is not needed: captions are drawn in the browser and sent as PNGs.
{ pkgs }: {
  deps = [
    pkgs.ffmpeg-full
  ];
}
