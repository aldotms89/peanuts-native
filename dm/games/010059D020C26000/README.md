# MARVEL Cosmic Invasion

Update 1.0.2 (v131072) uses SDK 20.5.15, .NET NativeAOT, FNA/FNA3D, SDL3,
FAudio and FMOD. FNA3D's OpenGL backend draws through EGL and uses MojoShader
to generate GLSL at runtime. The Android pack contains rewritten main and sdk, and the original
NUP supplies the matching ExeFS and RomFS.

## Status

On 0.1.9 the game reached SDL, fell back from Vulkan
to OpenGL and stopped at `eglGetDisplay`. The experimental EGL bridge added VI window support.
The updated bridge reaches a current OpenGL ES 3.2 context on the Adreno 740.
The point-sprite skip passed the next reported run. FNA3D then aborted when
its debug callback reported `pname 34049 is not supported for this API call`.
The bridge now ignores texture LOD bias on GLES. A later Adreno 740 run
with Turnip reached global asset preload and started audio. It created
800×480 and 1920×1080 EGL surfaces, with hardware-buffer support in both EGL
and Vulkan. The window stayed black and neither first-frame marker appeared.
The subsequent swap counters stayed at zero for minutes on the 1920×1080
VI surface after audio started. A tick-zero thread dump on main build
`d72df31ad403322f59be2886395e2489` identified a deadlock on the OpenGL startup
path. With the guest Vulkan profile, FNA3D's SDL GPU Vulkan backend renders
at a reported 60 fps on the AYN Thor. The rotation fix still needs device
verification.

### OpenGL startup deadlock

- `0x1001`, `0x1008` and `0x100d` enter the same managed content-load
  monitor. The call at `main+0x1349214` takes its object from the same static
  slot on all three paths. NativeAOT parks each contender on its own wait
  object through the `pthread_cond_wait` import at `main+0x511650`. Releasing
  the monitor lets the runtime signal a contender.
- `0x100a` is inside the managed texture-load path. FNA3D compares its thread
  ID with the device creator's at `main+0x1a3420`, queues a texture creation
  request, and waits through SDL on the request's semaphore
  (`main+0x4bea4`, `sem_wait`). The queue drain in the renderer's present path
  at `main+0x1a0200` executes the command and posts the semaphore at
  `main+0x1a0254`. The main thread is still entering the content monitor,
  so it cannot reach that drain. The dump shows the wait chain and the
  disassembly identifies the signaling path. The dump does not record the
  managed monitor's owner ID.
- `0x100c` and `0x100e` use the runtime's timed wait path at
  `main+0x123e34` and resume every 100 ms. FMOD's mixer and update thread
  continue to exchange successful signals. The indefinite waits in the
  cycle are parked, and the signaling code for the queued texture has yet
  to run.

## Profile

The first Android run entered the SDK's abort path from NativeAOT's
startup `exit(1)`. The SDK's no-return process-exit SVC returned to its caller
and the resulting abort gave no underlying error. Address space was the
leading candidate. The initial allocator reservation left about 256 MiB for
NativeAOT's 1.5 GiB region range. The 2.5 GiB `stdalloc_cap` and
`DOTNET_GCRegionRange=60000000` leave about 320 MiB of alias space after malloc,
the SDK node area and GC. See [.NET NativeAOT malloc and the GC region range](../../../peanuts-docs/reference/memory.md#net-nativeaot-malloc-and-the-gc-region-range).

`guest_vulkan` enables the existing VI-to-Android Vulkan bridge for this
main build. `FNA3D_FORCE_DRIVER=Vulkan` selects the image's SDL GPU backend
and its Vulkan driver. This avoids the OpenGL backend's dependency on a
present to complete worker-thread texture creation. Packs prepared for the
earlier OpenGL profile need to be rebuilt for the launcher to enable guest
Vulkan.

## Tested on

Earlier AYN Thor runs used an Adreno 740. The Qualcomm system driver reached
gameplay at a reported 60 fps with FNA3D Vulkan. An OpenGL run using Turnip
reached asset preload and audio with zero swaps. The source notes do not
record driver versions, Android version, RAM, frame times or game speed.

## Builds

Update 1.0.2 (v131072), SDK 20.5.15, main build
`d72df31ad403322f59be2886395e2489`. MojoShader generates SPIR-V at runtime
for SDL GPU. There are no NVN shader tables or Fast Prepare inputs.

## Open

- Repeat gameplay and verify compositor rotation on the rebased host with the
  Qualcomm system driver and Turnip. Check the upstream offline EOS stand-in.
- Replay the converted Android smoke route and record frame times, game speed and memory use.
- OpenGL startup still deadlocks before the first frame.
