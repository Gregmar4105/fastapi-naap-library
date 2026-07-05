import os
import sys
import numpy as np
import cv2

# Add backend directory to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from face_engine import face_engine

def test_face_engine():
    print("=== Testing Face Engine ===")
    print(f"Fallback mode active: {face_engine.use_fallback}")
    
    # Check if model files exist (if not in fallback)
    if not face_engine.use_fallback:
        from face_engine import YUNET_PATH, SFACE_PATH
        print(f"YuNet model path: {YUNET_PATH} (Exists: {os.path.exists(YUNET_PATH)})")
        print(f"SFace model path: {SFACE_PATH} (Exists: {os.path.exists(SFACE_PATH)})")
    
    # Create a dummy BGR image with a face-like shape or just a blank image to test execution
    print("Creating dummy image to test execution...")
    img = np.zeros((300, 300, 3), dtype=np.uint8)
    # Draw a circle to simulate a face
    cv2.circle(img, (150, 150), 80, (255, 255, 255), -1)
    
    # Test face embedding extraction (should return None or a fallback vector, but should not crash)
    print("Running face detection/embedding on dummy image...")
    embedding = face_engine.get_face_embedding(img)
    print(f"Embedding extracted: {embedding is not None}")
    if embedding:
        print(f"Embedding length: {len(embedding)}")
        print(f"First 5 values: {embedding[:5]}")
        
    # Test verification
    print("Testing face verification math...")
    emb1 = [0.1] * 128
    emb2 = [0.1] * 128
    match, score = face_engine.verify_faces(emb1, emb2)
    print(f"Self-match result: {match} (Score: {score})")
    
    emb3 = [-0.1] * 128
    match2, score2 = face_engine.verify_faces(emb1, emb3)
    print(f"Opposite-match result: {match2} (Score: {score2})")
    
    print("=== Test Complete ===")

if __name__ == "__main__":
    test_face_engine()
