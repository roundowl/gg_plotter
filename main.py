import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm
import sys

def plot_motorcycle_gg(csv_files, output_image='motorcycle_gg.png'):
    # 1. Load Data
    try:
        if isinstance(csv_files, list):
            df_list = []
            for file in csv_files:
                df_list.append(pd.read_csv(file, skipinitialspace=True))
            df = pd.concat(df_list, ignore_index=True)
        else:
            csv_file = csv_files
            df = pd.read_csv(csv_file, skipinitialspace=True)
    except Exception as e:
        print(f"Error reading CSV: {e}")
        return

    # 2. Basic Filtering
    # Filter out low speeds where physics (and GPS) get wonky
    # Assuming 'Speed' is in km/h based on Racebox standard
    min_speed_kph = 2.0
    df = df[df['Speed'] > min_speed_kph].copy()
    
    if len(df) == 0:
        print(f"No data points found above {min_speed_kph} kph.")
        return

    # 3. Determine Static G (Calibration)
    # We estimate the sensor's reading for 1G by looking at low-G moments
    # (going straight at constant speed). We take a median to avoid outliers.
    # If the sensor is perfect, this is 1.0.
    # We look for points where GForceX and GForceY are near 0.
    straight_line_data = df[(df['GForceX'].abs() < 0.1) & (df['Speed'] > 10)]
    
    if not straight_line_data.empty:
        static_z = straight_line_data['GForceZ'].median()
    else:
        static_z = 1.0 # Fallback
        
    print(f"Calibrated Static Vertical G: {static_z:.3f} g")

    # 4. Calculate True Lateral G (Improved Method)
    
    # Method A: Kinematics (Speed * Gyro)
    if 'GyroZ' in df.columns:
        # 1. Convert Units
        # Speed: km/h -> m/s
        v_ms = df['Speed'] / 3.6
        
        # Gyro: deg/s -> rad/s (Racebox usually exports deg/s)
        # Check if your data needs -1 or not. Usually Left Turn = Positive Yaw.
        gyro_rad = np.radians(df['GyroZ']) * -1
        
        # 2. Calculate Lat G in m/s^2
        # a = v * omega
        lat_accel_ms2 = v_ms * gyro_rad
        
        # 3. Convert to G's
        df['CalcLatG'] = lat_accel_ms2 / 9.81
        
        print("Using Speed * Gyro method.")

    # Method B: Lean Angle Geometry
    elif 'LeanAngle' in df.columns:
        # distinct sign handling isn't needed if LeanAngle is signed
        df['CalcLatG'] = np.tan(np.radians(df['LeanAngle']))
        print("Using Lean Angle Geometry method.")

    # Method C: Vertical G Estimation (Last Resort)
    # This creates the "Gap" and is only used if Gyro/Lean are missing.
    else:
        normalized_z = df['GForceZ'] / static_z
        normalized_z = np.maximum(normalized_z, 1.0)
        lateral_g_magnitude = np.sqrt(normalized_z**2 - 1.0)
        
        # Guess direction from GForceY (noisy)
        direction_sign = np.sign(df['GForceY'])
        df['CalcLatG'] = lateral_g_magnitude * direction_sign
        print("Warning: Using Vertical G method (expect visual artifacts/gap).")

    # 5. Longitudinal G
    # Just use GForceX (Braking/Accel).
    df['LongG'] = df['GForceX']

    # 6. Plotting - The "Bucket" Grid
    # Setup the figure
    plt.figure(figsize=(10, 10), facecolor='#1e1e1e')
    ax = plt.gca()
    ax.set_facecolor('#1e1e1e')

    # Define the grid range (e.g., -1.5g to 1.5g)
    limit = 1.0
    resolution = 0.01
    bins = np.arange(-limit, limit + resolution, resolution)

    # Create the Heatmap (2D Histogram)
    # weights=None just counts the points. 
    # cmin=1 ensures we don't plot empty pixels
    # norm=LogNorm() allows us to see the "outliers" (max lean) without
    # the straight-line driving washing out the colors.
    h = ax.hist2d(df['CalcLatG'], df['LongG'], 
                  bins=[bins, bins],
                  cmap='plasma',
                  norm=LogNorm(),
                  cmin=1)

    # 7. Aesthetics
    # Add friction circles for reference (0.5g and 1.0g)
    circle1 = plt.Circle((0, 0), 0.5, color='white', fill=False, linestyle='--', alpha=0.5, label='0.5g')
    circle2 = plt.Circle((0, 0), 1.0, color='white', fill=False, linestyle=':', alpha=0.5, label='1.0g')
    ax.add_patch(circle1)
    ax.add_patch(circle2)

    # Labels and Titles
    ax.set_xlabel('  Left | Right', color='white', fontsize=12) # Spaces to center the text
    ax.set_ylabel('Brake | Accel', color='white', fontsize=12)
    # ax.set_title('G-G Diagram', color='white', fontsize=16, pad=20)
    
    # Fix axis colors
    ax.tick_params(colors='white', which='both')
    ax.spines['bottom'].set_color('white')
    ax.spines['top'].set_color('white') 
    ax.spines['right'].set_color('white')
    ax.spines['left'].set_color('white')
    
    # Add colorbar
    # cb = plt.colorbar(h[3], ax=ax, pad=0.02)
    # cb.set_label('Dots', color='white')
    # cb.ax.yaxis.set_tick_params(color='white')
    # plt.setp(plt.getp(cb.ax.axes, 'yticklabels'), color='white')

    # Force square aspect ratio
    ax.set_aspect('equal')
    ax.set_xlim(-limit, limit)
    ax.set_ylim(-limit, limit)
    ax.grid(True, alpha=0.2)

    plt.tight_layout()
    
    # Show or Save
    print(f"Plot generated. Saving to {output_image}...")
    plt.savefig(output_image, dpi=100, bbox_inches='tight')
    plt.show()

if __name__ == "__main__":
    date = '11-01-2026'
    folder = 'C:\\Users\\roundowl\\Downloads\\'
    list_of_inputs = []
    for file in os.listdir(folder):
        try:
            if file.index(date) != 0:
                list_of_inputs.append(folder + file)
        except ValueError:
            continue
    plot_motorcycle_gg(list_of_inputs, f'{date}_lean.png')