import os
import urllib.request
import cv2
import numpy as np
import base64
import json

# URLs for OpenCV Zoo models
YUNET_URL = "https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx"
SFACE_URL = "https://github.com/opencv/opencv_zoo/raw/main/models/face_recognition_sface/face_recognition_sface_2021dec.onnx"

MODELS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models")
YUNET_PATH = os.path.join(MODELS_DIR, "face_detection_yunet.onnx")
SFACE_PATH = os.path.join(MODELS_DIR, "face_recognition_sface.onnx")

class FaceEngine:
    def __init__(self):
        self.detector = None
        self.recognizer = None
        self.use_fallback = False
        
        # Ensure models directory exists
        os.makedirs(MODELS_DIR, exist_ok=True)
        
        # Initialize models
        self.initialize_models()

    def download_file(self, url, dest_path):
        print(f"Downloading {url} to {dest_path}...")
        try:
            urllib.request.urlretrieve(url, dest_path)
            print("Download complete.")
            return True
        except Exception as e:
            print(f"Error downloading {url}: {e}")
            return False

    def initialize_models(self):
        # Download YuNet if not exists
        if not os.path.exists(YUNET_PATH):
            success = self.download_file(YUNET_URL, YUNET_PATH)
            if not success:
                self.use_fallback = True
        
        # Download SFace if not exists
        if not os.path.exists(SFACE_PATH):
            success = self.download_file(SFACE_URL, SFACE_PATH)
            if not success:
                self.use_fallback = True
                
        if not self.use_fallback:
            try:
                # Load YuNet detector
                # We initialize with a default input size (will be updated per image)
                self.detector = cv2.FaceDetectorYN.create(
                    model=YUNET_PATH,
                    config="",
                    input_size=(320, 320),
                    score_threshold=0.9,
                    nms_threshold=0.3,
                    top_k=5000
                )
                
                # Load SFace recognizer
                self.recognizer = cv2.FaceRecognizerSF.create(
                    model=SFACE_PATH,
                    config=""
                )
                print("Face Engine initialized successfully using YuNet and SFace ONNX models.")
            except Exception as e:
                print(f"Error loading ONNX models in OpenCV: {e}. Falling back to Haar Cascade.")
                self.use_fallback = True
        
        if self.use_fallback:
            # Fallback using Haar Cascades
            cascade_path = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
            if os.path.exists(cascade_path):
                self.face_cascade = cv2.CascadeClassifier(cascade_path)
                print("Face Engine initialized in FALLBACK mode using Haar Cascade.")
            else:
                self.face_cascade = None
                print("Warning: Haar Cascade XML file not found. Face detection will be disabled.")

    def decode_base64_image(self, base64_str):
        """Decode base64 image string to OpenCV image (BGR)"""
        try:
            if "," in base64_str:
                base64_str = base64_str.split(",")[1]
            img_data = base64.b64decode(base64_str)
            nparr = np.frombuffer(img_data, np.uint8)
            img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            return img
        except Exception as e:
            print(f"Error decoding base64 image: {e}")
            return None

    def get_face_embedding(self, img):
        """Detect the main face in an image and return its 128-dimensional embedding"""
        if img is None:
            return None

        if not self.use_fallback and self.detector and self.recognizer:
            try:
                # Update detector input size to match image dimensions
                h, w, _ = img.shape
                self.detector.setInputSize((w, h))
                
                # Detect faces
                retval, faces = self.detector.detect(img)
                
                if faces is not None and len(faces) > 0:
                    # Align the face and extract features using SFace
                    aligned_face = self.recognizer.alignCrop(img, faces[0])
                    feature = self.recognizer.feature(aligned_face)
                    # Convert to list of floats
                    embedding = feature[0].tolist()
                    return embedding
            except Exception as e:
                print(f"ONNX face embedding extraction failed: {e}. Trying fallback.")
                
        # Fallback detection
        if hasattr(self, 'face_cascade') and self.face_cascade:
            try:
                gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
                faces = self.face_cascade.detectMultiScale(gray, 1.1, 4)
                if len(faces) > 0:
                    # Extract a simple feature vector (e.g. average color values in a grid)
                    # as a fallback embedding so that the system is fully testable.
                    x, y, w, h = faces[0]
                    face_roi = gray[y:y+h, x:x+w]
                    resized = cv2.resize(face_roi, (16, 8)) # 128 pixels total
                    embedding = resized.flatten().astype(float).tolist()
                    # Normalize embedding
                    norm = np.linalg.norm(embedding)
                    if norm > 0:
                        embedding = (np.array(embedding) / norm).tolist()
                    return embedding
            except Exception as e:
                print(f"Fallback face embedding extraction failed: {e}")
                
        return None

    def get_embedding_from_base64(self, base64_str):
        img = self.decode_base64_image(base64_str)
        return self.get_face_embedding(img)

    def verify_faces(self, embedding1, embedding2, threshold=0.36):
        """Compare two embeddings. Returns (is_match, confidence_score)"""
        if not embedding1 or not embedding2:
            return False, 0.0
            
        feat1 = np.array([embedding1], dtype=np.float32)
        feat2 = np.array([embedding2], dtype=np.float32)
        
        if not self.use_fallback and self.recognizer:
            try:
                # Use SFace cosine similarity match
                score = self.recognizer.match(feat1, feat2, cv2.FaceRecognizerSF_FR_COSINE)
                is_match = score > threshold
                # Map score to a percentage-like confidence
                confidence = float(max(0.0, min(1.0, (score + 1.0) / 2.0)))
                return bool(is_match), confidence
            except Exception as e:
                print(f"ONNX face match failed: {e}. Using fallback math.")
                
        # Fallback Cosine Similarity calculation
        try:
            dot_product = np.dot(embedding1, embedding2)
            norm1 = np.linalg.norm(embedding1)
            norm2 = np.linalg.norm(embedding2)
            if norm1 == 0 or norm2 == 0:
                return False, 0.0
            score = dot_product / (norm1 * norm2)
            
            # Fallback threshold is higher because the feature is simpler
            fallback_threshold = 0.85 if self.use_fallback else threshold
            is_match = score > fallback_threshold
            return bool(is_match), float(score)
        except Exception as e:
            print(f"Embedding comparison failed: {e}")
            return False, 0.0

# Singleton instance
face_engine = FaceEngine()
