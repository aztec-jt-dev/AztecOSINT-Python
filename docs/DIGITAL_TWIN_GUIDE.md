# Digital Twin Builder - Quick Start Guide

## Installation

```bash
cd /home/aztec/Documents/Apps/AztecOSINT

# Install dependencies
pip install -r requirements_twin.txt

# Set Gemini API key
export GEMINI_API_KEY="your_api_key_here"

# Set MongoDB password
export MONGO_PASSWORD="your_mongo_password"
```

## Complete Workflow Example

### 1. Import Services

```python
from nexus_osint.services.digital_twin_service import DigitalTwinService
from nexus_osint.services.config import ConfigService
from nexus_osint.models.twin_schemas import MeshQuality

# Get configuration
config = ConfigService()
mongo_uri = config.get_mongo_uri()
gemini_key = config.get("api_keys")["gemini"]

# Initialize service
twin_service = DigitalTwinService(
    mongo_uri=mongo_uri,
    gemini_api_key=gemini_key
)
```

### 2. Create Digital Twin

```python
import asyncio

async def create_twin():
    # Create from multiple photos
    snapshot_id = await twin_service.create_digital_twin(
        photo_paths=[
            "/path/to/front_view.jpg",
            "/path/to/side_view.jpg",
            "/path/to/profile.jpg"
        ],
        case_id="case_001",
        target_name="John Doe",
        intel_object_id="507f1f77bcf86cd799439011",
        quality=MeshQuality.HIGH,
        generate_age_variants=True  # Generate +5, +10 year predictions
    )
    
    print(f"✅ Digital twin created: {snapshot_id}")
    
    # Retrieve snapshot
    snapshot = await twin_service.get_snapshot(snapshot_id)
    print(f"  - Vertices: {snapshot.base_mesh.vertex_count}")
    print(f"  - Confidence: {snapshot.gemini_analysis.confidence_score:.2f}")
    print(f"  - Head shape: {snapshot.gemini_analysis.head_shape.value}")
    print(f"  - Skin tone: {snapshot.gemini_analysis.skin_tone_hex}")
    print(f"  - Age predictions: {len(snapshot.age_predictions)}")

# Run
asyncio.run(create_twin())
```

### 3. Display in Viewer

```python
from PySide6.QtWidgets import QApplication
from nexus_osint.views.widgets.twin_viewer import TwinViewer

app = QApplication([])

# Create viewer widget
viewer = TwinViewer()

# Download assets from GridFS
assets = await twin_service.download_snapshot_assets(
    snapshot_id="twin_johndoe_1703500000",
    output_dir="/tmp/twin_assets"
)

# Load in viewer
viewer.load_snapshot(
    snapshot_id="twin_johndoe_1703500000",
    model_url=f"file://{assets['mesh']}",
    texture_url=f"file://{assets['texture_diffuse']}"
)

viewer.show()
app.exec()
```

## Component Usage

### IdentityEngine (Gemini Analysis)

```python
from nexus_osint.ai.identity_engine import IdentityEngine

engine = IdentityEngine(api_key="your_key")

# Analyze multiple photos
analysis = engine.analyze_facial_structure(
    photo_paths=["photo1.jpg", "photo2.jpg"],
    target_name="Suspect"
)

print(f"Head Shape: {analysis.head_shape}")
print(f"Landmarks: {len(analysis.facial_landmarks)}")

for mark in analysis.identifying_marks:
    print(f"  - {mark.type}: {mark.description}")

# Age progression
age_result = engine.generate_age_progression(
    base_photo_path="current.jpg",
    years_forward=10,
    current_age=30
)

print(f"Predicted age 40 changes:")
for change in age_result["skin_changes"]:
    print(f"  - {change}")
```

### MeshGenerator

```python
from nexus_osint.ai.mesh_generator import MeshGenerator
from nexus_osint.models.twin_schemas import MeshQuality

generator = MeshGenerator(model_pack="buffalo_l")

metadata = generator.generate_mesh_from_photo(
    photo_path="face.jpg",
    output_path="/output/model.obj",
    quality=MeshQuality.HIGH,
    gemini_analysis=analysis  # Optional refinement
)

print(f"Mesh: {metadata['vertex_count']} vertices")
print(f"Texture: {metadata['texture_path']}")
```

### GridFSManager

```
python
from nexus_osint.services.gridfs_manager import GridFSManager

gridfs = GridFSManager(mongo_uri)

# Upload photo
photo_id = await gridfs.upload_photo(
    file_path="suspect.jpg",
    case_id="case_001"
)

# Upload mesh
mesh_id = await gridfs.upload_mesh(
    file_path="model.obj",
    snapshot_id="twin_001",
    poly_count=12000,
    vertex_count=6000
)

# Download
await gridfs.download_file(mesh_id, "/downloads/model.obj")

# Get metadata
metadata = await gridfs.get_file_metadata(photo_id)
print(metadata)
```

## MongoDB Queries

### Find High-Confidence Twins

```javascript
db['3d_snapshots'].find({
  "gemini_analysis.confidence_score": { $gt: 0.85 }
}).sort({ "created_at": -1 })
```

### Get Twins with Age Predictions

```javascript
db['3d_snapshots'].find({
  "age_predictions": { $exists: true, $ne: [] }
})
```

### List by Case

```javascript
db['3d_snapshots'].find({ "case_id": "case_001" })
```

## Troubleshooting

### InsightFace Model Download Issues

```bash
# Manual model download
python -c "from insightface.app import FaceAnalysis; app = FaceAnalysis(name='buffalo_l'); app.prepare(ctx_id=-1)"
```

### Gemini API Rate Limits

- Free tier: 60 requests/minute
- Consider caching analysis results
- Use batch processing for multiple targets

### GridFS File Size Limits

- Default chunk size: 255KB
- Max file size: 16MB (use multiple chunks for larger files)
- For large meshes, consider compression

## Performance Tips

1. **Mesh Quality**: Start with `MEDIUM`, only use `HIGH`/`ULTRA` when needed
2. **Photo Resolution**: 1024x1024 is optimal for Gemini
3. **Caching**: Store Gemini analysis to avoid re-processing
4. **Parallel Processing**: Use async/await for batch operations

## Next Steps

- Integrate into main NexusOSINT UI
- Add real-time refinement triggers
- Implement mesh morphing for updates
- Create evidence board visualization
