## Table of content

- [Environmental Setup](#environmental-setup)
- [Dataset preperation](#dataset-preperation)

## Environmental Setup

Run following setup scripts:

```bash
# For IsaacSim training
# Requires Ubuntu 22.04 or later due to IsaacSim dependencies
bash scripts/setup_isaacsim.sh

# For motion retargeting
bash scripts/setup_retargeting.sh

# Some additional requirements
python -m pip install requests tqdm
```

## Dataset preperation (Under `hssim` environment)

0. Follow [PHC's instruction](https://github.com/ZhengyiLuo/PHC/blob/master/README.MD?plain=1#L136C4-L136C12) to prepare SMPL and SMPL-X body model, and install additional requirements:
    ```bash
    pip list --format=freeze > /tmp/hssim-constraints.txt
    
    pip install -v --no-build-isolation -c /tmp/hssim-constraints.txt \
        git+https://github.com/ZhengyiLuo/SMPLSim.git \
        git+https://github.com/mattloper/chumpy.git \
        mujoco==3.10.0 glfw PyOpenGL

    rm /tmp/hssim-constraints.txt
    ```

1. Register accounts on [AMASS](https://amass.is.tue.mpg.de/), and then export your the username and password with the following commands:

    ```bash
    export AMASS_USERNAME=<YOUR_AMASS_EMAIL>con
    export AMASS_PASSWORD=<YOUR_AMASS_PASSWD>
    
    # check if your credentials are exported correctly
    echo $AMASS_USERNAME
    echo $AMASS_PASSWORD
    ```

2. Download selected AMASS datasets (SMPL+H G) following [PHC](https://github.com/ZhengyiLuo/PHC/blob/master/scripts/data_process/convert_amass_data.py#L59) with:

    ```bash
    # (Optional) Preview the 19 selected archives
    python scripts/data_process/download_amass.py --dry_run

    # Download the SMPL+H G archives (w/o extraction).
    python scripts/data_process/download_amass.py --out_folder /ALG/cenhm/datasets/AMASS
    ```
    After downloading, extract the downloaded AMASS archives into the same directory:

    ```bash
    python scripts/data_process/extract_amass.py --data_dir /ALG/cenhm/datasets/AMASS
    ```

3. Convert AMASS into a PHC `.pkl` motion library following the original
   [PHC conversion script](https://github.com/ZhengyiLuo/PHC/blob/master/scripts/data_process/convert_amass_data.py).
   [ReActor](https://arxiv.org/html/2605.06593v1) adopts PHC's AMASS filtering criteria.

    ```bash
    python scripts/data_process/convert_amass_data.py --path /ALG/cenhm/datasets/AMASS --process_split train --output /ALG/cenhm/datasets/AMASS/amass_train.pkl  --upright_start
    python scripts/data_process/convert_amass_data.py --path /ALG/cenhm/datasets/AMASS --process_split test --output /ALG/cenhm/datasets/AMASS/amass_test.pkl  --upright_start
    python scripts/data_process/convert_amass_data.py --path /ALG/cenhm/datasets/AMASS --process_split valid --output /ALG/cenhm/datasets/AMASS/amass_valid.pkl  --upright_start
    ```

4. Visualize with the built Isaac Sim:

    On the local computer, launch the prepared AMASS preview (using the copied `amass_train.pkl`):

    ```bash
    ~/repo/IsaacSim/_build/amass_preview/start.sh
    ```

    The viewer opens a local window. **Space**: pause/resume; **R**: restart; **T**: next motion.

    To open the full Isaac Sim GUI separately:

    ```bash
    ~/repo/IsaacSim/_build/linux-x86_64/release/isaac-sim.sh
    ```
