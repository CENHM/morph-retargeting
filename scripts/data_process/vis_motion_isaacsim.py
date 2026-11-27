#!/usr/bin/env python3
"""Replay a converted PHC AMASS .pkl motion library in Isaac Sim 5.1.

Inspired by PHC's MuJoCo viewer:
https://github.com/ZhengyiLuo/PHC/blob/master/scripts/vis/vis_motion_mj.py

Uses the stored poses directly, without MotionLibSMPL's height/heading changes.
Space: pause/resume; R: restart; T: next motion.
"""

import argparse
from pathlib import Path
import sys
import time
import traceback


def play(app, args):
    import carb.input
    import joblib
    import numpy as np
    import omni.appwindow
    import omni.kit.commands
    import omni.usd
    import torch
    from isaacsim.core.utils.extensions import enable_extension
    from isaacsim.core.utils.viewports import set_camera_view
    from pxr import Gf, Usd, UsdGeom, UsdLux, UsdPhysics

    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from poselib.poselib.skeleton.skeleton3d import SkeletonState, SkeletonTree

    motions = joblib.load(args.motion_file)
    motion_keys = list(motions)
    skeleton = SkeletonTree.from_mjcf(str(args.mjcf))

    omni.usd.get_context().new_stage()
    stage = omni.usd.get_context().get_stage()
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(stage, 1.0)
    stage.SetDefaultPrim(UsdGeom.Xform.Define(stage, "/World").GetPrim())

    enable_extension("isaacsim.asset.importer.mjcf")
    success, config = omni.kit.commands.execute("MJCFCreateImportConfig")
    if not success:
        raise RuntimeError("Could not create MJCF import configuration")
    config.set_fix_base(False)
    config.set_create_physics_scene(False)
    config.set_make_default_prim(True)
    success, _ = omni.kit.commands.execute(
        "MJCFCreateAsset",
        mjcf_path=str(args.mjcf.resolve()),
        import_config=config,
        prim_path="/SMPL",
    )
    if not success:
        raise RuntimeError(f"Could not import {args.mjcf}")

    # Replay body transforms without physics changing the recorded motion.
    bodies = {}
    for prim in Usd.PrimRange(stage.GetPrimAtPath("/SMPL")):
        if prim.HasAPI(UsdPhysics.RigidBodyAPI):
            bodies[prim.GetName()] = prim
            UsdPhysics.RigidBodyAPI(prim).CreateRigidBodyEnabledAttr(False)
        if prim.IsA(UsdPhysics.Joint):
            UsdPhysics.Joint(prim).CreateJointEnabledAttr(False)
        if prim.HasAPI(UsdPhysics.ArticulationRootAPI):
            prim.RemoveAPI(UsdPhysics.ArticulationRootAPI)

    body_ops = []
    for name in skeleton.node_names:
        xform = UsdGeom.Xformable(bodies[name])
        xform.ClearXformOpOrder()
        translation = xform.AddTranslateOp()
        orientation = xform.AddOrientOp(UsdGeom.XformOp.PrecisionDouble)
        # Each body receives a world pose, regardless of the imported hierarchy.
        xform.SetResetXformStack(True)
        body_ops.append((translation, orientation))

    ground = UsdGeom.Cube.Define(stage, "/World/Ground")
    ground.CreateSizeAttr(1.0)
    ground.CreateDisplayColorAttr([(0.22, 0.22, 0.25)])
    ground.AddTranslateOp().Set(Gf.Vec3d(0, 0, -0.03))
    ground.AddScaleOp().Set(Gf.Vec3f(200, 200, 0.02))
    light = UsdLux.DomeLight.Define(stage, "/World/Light")
    light.CreateIntensityAttr(1000)

    motion_index = args.motion_index
    frame, paused = 0, False

    def load_motion():
        key = motion_keys[motion_index]
        motion = motions[key]
        state = SkeletonState.from_rotation_and_root_translation(
            skeleton,
            torch.as_tensor(motion["pose_quat"], dtype=torch.float32),
            torch.as_tensor(motion["root_trans_offset"], dtype=torch.float32),
            is_local=True,
        )
        positions = state.global_translation.numpy()
        # PoseLib uses xyzw; USD uses wxyz.
        rotations = state.global_rotation.numpy()[..., [3, 0, 1, 2]]
        target = positions[0, 0].astype(np.float64)
        set_camera_view(eye=target + [3, -3, 1.5], target=target)
        print(f"[{motion_index + 1}/{len(motion_keys)}] {key}: "
              f"{len(positions)} frames, {motion['fps']} FPS", flush=True)
        return positions, rotations, float(motion["fps"])

    positions, rotations, fps = load_motion()

    def on_keyboard(event):
        nonlocal motion_index, frame, paused, positions, rotations, fps
        if event.type == carb.input.KeyboardEventType.KEY_PRESS:
            if event.input == carb.input.KeyboardInput.SPACE:
                paused = not paused
            elif event.input == carb.input.KeyboardInput.R:
                frame = 0
            elif event.input == carb.input.KeyboardInput.T:
                motion_index = (motion_index + 1) % len(motion_keys)
                positions, rotations, fps = load_motion()
                frame = 0
        return True

    if not args.headless or args.livestream:
        input_interface = carb.input.acquire_input_interface()
        keyboard = omni.appwindow.get_default_app_window().get_keyboard()
        subscription = input_interface.subscribe_to_keyboard_events(keyboard, on_keyboard)
    print("Space: pause/resume | R: restart | T: next motion", flush=True)
    rendered_frames = 0
    try:
        while app.is_running() and (args.num_frames == 0 or rendered_frames < args.num_frames):
            start = time.perf_counter()
            for i, (translation, orientation) in enumerate(body_ops):
                translation.Set(Gf.Vec3d(*positions[frame, i].astype(float)))
                q = rotations[frame, i].astype(float)
                orientation.Set(Gf.Quatd(q[0], Gf.Vec3d(*q[1:])))
            if not paused:
                frame = (frame + 1) % len(positions)
            app.update()
            rendered_frames += 1
            time.sleep(max(0, 1 / fps - (time.perf_counter() - start)))
    finally:
        if not args.headless or args.livestream:
            input_interface.unsubscribe_to_keyboard_events(keyboard, subscription)
    print(f"Rendered {rendered_frames} frames.", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--motion_file", type=Path, required=True, help="Converted PHC .pkl library")
    parser.add_argument("--motion_index", type=int, default=0, help="Initial motion index (zero-based)")
    parser.add_argument("--mjcf", type=Path, default=Path(__file__).resolve().parent / "mjcf/smpl_humanoid.xml",
                        help="SMPL MJCF used during conversion")
    parser.add_argument("--headless", action="store_true", help="Run without a GUI")
    parser.add_argument("--livestream", action="store_true", help="Enable headless WebRTC streaming")
    parser.add_argument("--stream_ip", type=str, help="Server IP reachable from the streaming client")
    parser.add_argument("--num_frames", type=int, default=0, help="Exit after N rendered frames; 0 runs until closed")
    args = parser.parse_args()

    if args.livestream:
        sys.argv += ["--enable", "omni.services.livestream.nvcf",
                     "--/app/livestream/fixedHostPort=47998"]
        if args.stream_ip:
            sys.argv.append(f"--/app/livestream/publicEndpointAddress={args.stream_ip}")

    from isaacsim import SimulationApp

    app = SimulationApp({"headless": args.headless or args.livestream, "width": 1280, "height": 720,
                         "hide_ui": False if args.livestream else None,
                         "multi_gpu": False, "active_gpu": 0, "physics_gpu": 0})
    try:
        play(app, args)
    except Exception:
        traceback.print_exc()
        app.app.post_quit(1)
        raise
    finally:
        app.close()


if __name__ == "__main__":
    main()
