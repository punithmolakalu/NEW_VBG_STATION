"""Test script to verify camera detection and connection"""
import cv2
import sys
import warnings
import io

def test_camera_detection():
    """Test camera detection"""
    print("=" * 60)
    print("TESTING CAMERA DETECTION")
    print("=" * 60)
    
    original_stderr = sys.stderr
    sys.stderr = io.StringIO()
    
    available = []
    consecutive_failures = 0
    
    try:
        for i in range(10):
            cap = None
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    print(f"Testing camera index {i}...")
                    cap = cv2.VideoCapture(i, cv2.CAP_DSHOW)
                    if not cap.isOpened():
                        if cap:
                            cap.release()
                        cap = cv2.VideoCapture(i)
                    
                    if cap and cap.isOpened():
                        ret, frame = cap.read()
                        if ret:
                            name = f"Laptop Camera (Index {i})" if i == 0 else f"USB Camera {i} (Index {i})"
                            available.append((i, name))
                            print(f"  [OK] Found: {name}")
                            consecutive_failures = 0
                        else:
                            print(f"  [FAIL] Camera {i} opened but cannot read frame")
                            consecutive_failures += 1
                    else:
                        print(f"  [FAIL] Camera {i} cannot be opened")
                        consecutive_failures += 1
                        
                    if consecutive_failures >= 3 and len(available) > 0:
                        print(f"Stopping after {consecutive_failures} consecutive failures")
                        break
            except Exception as e:
                print(f"  [FAIL] Exception testing camera {i}: {e}")
                consecutive_failures += 1
            finally:
                if cap:
                    try:
                        cap.release()
                    except:
                        pass
    finally:
        sys.stderr = original_stderr
    
    print("=" * 60)
    print(f"RESULT: Found {len(available)} camera(s)")
    for idx, name in available:
        print(f"  - Index {idx}: {name}")
    print("=" * 60)
    
    return available

def test_camera_connection(index):
    """Test connecting to a specific camera"""
    print(f"\n{'=' * 60}")
    print(f"TESTING CONNECTION TO CAMERA INDEX {index}")
    print("=" * 60)
    
    original_stderr = sys.stderr
    sys.stderr = io.StringIO()
    
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            print(f"Attempting to open camera {index}...")
            cap = cv2.VideoCapture(index, cv2.CAP_DSHOW)
            if not cap.isOpened():
                if cap:
                    cap.release()
                print("DirectShow failed, trying default backend...")
                cap = cv2.VideoCapture(index)
            
            if not cap.isOpened():
                print(f"[FAIL] Cannot open camera index {index}")
                return False
            
            print(f"[OK] Camera {index} opened successfully")
            
            # Try to read a frame
            print("Attempting to read frame...")
            ret, frame = cap.read()
            if ret and frame is not None:
                print(f"[OK] SUCCESS: Frame read successfully (shape: {frame.shape})")
                cap.release()
                return True
            else:
                print(f"[FAIL] Cannot read frame from camera {index}")
                cap.release()
                return False
    except Exception as e:
        print(f"[FAIL] EXCEPTION: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        sys.stderr = original_stderr

if __name__ == "__main__":
    print("Camera Connection Test")
    print("=" * 60)
    
    # Test detection
    cameras = test_camera_detection()
    
    # Test connection to each detected camera
    if cameras:
        for idx, name in cameras:
            test_camera_connection(idx)
    else:
        print("\nNo cameras detected. Please check:")
        print("  1. Cameras are physically connected")
        print("  2. Cameras are recognized by Windows Device Manager")
        print("  3. No other application is using the cameras")
        print("  4. Camera drivers are installed")

