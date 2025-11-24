# Edge AI Prototype: Recyclable Items Classification
# This notebook trains a lightweight model and converts it to TensorFlow Lite

import tensorflow as tf
from tensorflow import keras
from tensorflow.keras import layers
from tensorflow.keras.applications import MobileNetV2
import numpy as np
import matplotlib.pyplot as plt
from sklearn.model_selection import train_test_split
import os
import pathlib

print(f"TensorFlow Version: {tf.__version__}")

# ============================================================================
# PART 1: DATA PREPARATION
# ============================================================================

def create_sample_dataset():
    """
    Creates a sample dataset for recyclable items classification.
    Categories: plastic, paper, glass, metal, cardboard, trash
    
    For real implementation, download from:
    https://www.kaggle.com/datasets/asdasdasasdas/garbage-classification
    """
    print("Setting up data pipeline...")
    
    # For demonstration, we'll use CIFAR-10 as a proxy
    # In real implementation, replace with actual recyclables dataset
    (x_train, y_train), (x_test, y_test) = keras.datasets.cifar10.load_data()
    
    # Simulate 6 recyclable categories (using first 6 CIFAR classes)
    num_classes = 6
    mask_train = y_train.flatten() < num_classes
    mask_test = y_test.flatten() < num_classes
    
    x_train = x_train[mask_train]
    y_train = y_train[mask_train]
    x_test = x_test[mask_test]
    y_test = y_test[mask_test]
    
    # Normalize
    x_train = x_train.astype('float32') / 255.0
    x_test = x_test.astype('float32') / 255.0
    
    return x_train, y_train, x_test, y_test, num_classes

# Class names for recyclable items
CLASS_NAMES = ['Plastic', 'Paper', 'Glass', 'Metal', 'Cardboard', 'Trash']

# ============================================================================
# PART 2: BUILD LIGHTWEIGHT MODEL FOR EDGE DEPLOYMENT
# ============================================================================

def build_edge_optimized_model(input_shape=(32, 32, 3), num_classes=6):
    """
    Builds a MobileNetV2-based model optimized for edge deployment.
    MobileNetV2 uses depthwise separable convolutions for efficiency.
    """
    print("\nBuilding Edge-Optimized Model...")
    
    # Use MobileNetV2 as base (designed for mobile/edge devices)
    base_model = MobileNetV2(
        input_shape=input_shape,
        include_top=False,
        weights=None,  # Train from scratch for small dataset
        alpha=0.5  # Width multiplier - reduces model size
    )
    
    # Build complete model
    model = keras.Sequential([
        # Input layer
        layers.Input(shape=input_shape),
        
        # Data augmentation (happens on-device during inference)
        layers.RandomFlip("horizontal"),
        layers.RandomRotation(0.1),
        
        # Base model
        base_model,
        
        # Classification head
        layers.GlobalAveragePooling2D(),
        layers.Dropout(0.2),
        layers.Dense(128, activation='relu'),
        layers.Dropout(0.2),
        layers.Dense(num_classes, activation='softmax')
    ])
    
    return model

def build_custom_lightweight_model(input_shape=(32, 32, 3), num_classes=6):
    """
    Alternative: Custom ultra-lightweight model for resource-constrained devices.
    """
    model = keras.Sequential([
        layers.Input(shape=input_shape),
        
        # First Conv Block
        layers.Conv2D(16, 3, padding='same', activation='relu'),
        layers.BatchNormalization(),
        layers.MaxPooling2D(),
        
        # Second Conv Block
        layers.Conv2D(32, 3, padding='same', activation='relu'),
        layers.BatchNormalization(),
        layers.MaxPooling2D(),
        
        # Third Conv Block
        layers.Conv2D(64, 3, padding='same', activation='relu'),
        layers.BatchNormalization(),
        layers.MaxPooling2D(),
        
        # Classification Head
        layers.GlobalAveragePooling2D(),
        layers.Dense(64, activation='relu'),
        layers.Dropout(0.3),
        layers.Dense(num_classes, activation='softmax')
    ], name='lightweight_recycler')
    
    return model

# ============================================================================
# PART 3: TRAINING
# ============================================================================

def train_model(model, x_train, y_train, x_val, y_val, epochs=20):
    """
    Trains the model with appropriate callbacks for edge optimization.
    """
    print("\nCompiling model...")
    model.compile(
        optimizer=keras.optimizers.Adam(learning_rate=0.001),
        loss='sparse_categorical_crossentropy',
        metrics=['accuracy']
    )
    
    print(model.summary())
    
    # Callbacks for training
    callbacks = [
        keras.callbacks.EarlyStopping(
            monitor='val_accuracy',
            patience=5,
            restore_best_weights=True
        ),
        keras.callbacks.ReduceLROnPlateau(
            monitor='val_loss',
            factor=0.5,
            patience=3,
            min_lr=1e-7
        )
    ]
    
    print("\nTraining model...")
    history = model.fit(
        x_train, y_train,
        validation_data=(x_val, y_val),
        epochs=epochs,
        batch_size=32,
        callbacks=callbacks,
        verbose=1
    )
    
    return history

# ============================================================================
# PART 4: MODEL EVALUATION
# ============================================================================

def evaluate_model(model, x_test, y_test):
    """
    Evaluates model performance.
    """
    print("\nEvaluating model on test set...")
    test_loss, test_accuracy = model.evaluate(x_test, y_test, verbose=0)
    
    print(f"Test Accuracy: {test_accuracy*100:.2f}%")
    print(f"Test Loss: {test_loss:.4f}")
    
    # Detailed predictions
    predictions = model.predict(x_test, verbose=0)
    predicted_classes = np.argmax(predictions, axis=1)
    
    # Per-class accuracy
    print("\nPer-Class Accuracy:")
    for i, class_name in enumerate(CLASS_NAMES):
        mask = (y_test.flatten() == i)
        if mask.sum() > 0:
            class_acc = (predicted_classes[mask] == i).mean()
            print(f"  {class_name}: {class_acc*100:.2f}%")
    
    return test_accuracy, predictions

# ============================================================================
# PART 5: TENSORFLOW LITE CONVERSION
# ============================================================================

def convert_to_tflite(model, representative_data=None):
    """
    Converts trained model to TensorFlow Lite format with optimizations.
    """
    print("\n" + "="*60)
    print("CONVERTING TO TENSORFLOW LITE")
    print("="*60)
    
    # Basic conversion
    converter = tf.lite.TFLiteConverter.from_keras_model(model)
    
    # Apply optimizations for edge deployment
    converter.optimizations = [tf.lite.Optimize.DEFAULT]
    
    # Optional: Quantization for even smaller model
    # This reduces model size by 4x with minimal accuracy loss
    if representative_data is not None:
        def representative_dataset():
            for i in range(100):
                yield [representative_data[i:i+1].astype(np.float32)]
        
        converter.representative_dataset = representative_dataset
        converter.target_spec.supported_ops = [tf.lite.OpsSet.TFLITE_BUILTINS_INT8]
        converter.inference_input_type = tf.uint8
        converter.inference_output_type = tf.uint8
    
    # Convert
    tflite_model = converter.convert()
    
    return tflite_model

def save_tflite_model(tflite_model, filename='recyclable_classifier.tflite'):
    """
    Saves TFLite model to file.
    """
    with open(filename, 'wb') as f:
        f.write(tflite_model)
    
    file_size = os.path.getsize(filename) / 1024  # KB
    print(f"\nTFLite model saved: {filename}")
    print(f"Model size: {file_size:.2f} KB")
    
    return file_size

# ============================================================================
# PART 6: TFLITE MODEL TESTING
# ============================================================================

def test_tflite_model(tflite_model, test_images, test_labels):
    """
    Tests TFLite model and compares with original model.
    """
    print("\n" + "="*60)
    print("TESTING TENSORFLOW LITE MODEL")
    print("="*60)
    
    # Load TFLite model
    interpreter = tf.lite.Interpreter(model_content=tflite_model)
    interpreter.allocate_tensors()
    
    # Get input/output details
    input_details = interpreter.get_input_details()
    output_details = interpreter.get_output_details()
    
    print(f"\nInput shape: {input_details[0]['shape']}")
    print(f"Output shape: {output_details[0]['shape']}")
    print(f"Input dtype: {input_details[0]['dtype']}")
    
    # Test on sample images
    num_test_samples = min(100, len(test_images))
    correct = 0
    
    import time
    inference_times = []
    
    for i in range(num_test_samples):
        # Prepare input
        input_data = test_images[i:i+1]
        
        # Handle quantized models
        if input_details[0]['dtype'] == np.uint8:
            input_scale, input_zero_point = input_details[0]['quantization']
            input_data = input_data / input_scale + input_zero_point
            input_data = input_data.astype(np.uint8)
        else:
            input_data = input_data.astype(np.float32)
        
        # Run inference
        interpreter.set_tensor(input_details[0]['index'], input_data)
        
        start_time = time.time()
        interpreter.invoke()
        inference_time = (time.time() - start_time) * 1000  # ms
        inference_times.append(inference_time)
        
        # Get output
        output_data = interpreter.get_tensor(output_details[0]['index'])
        
        # Handle quantized output
        if output_details[0]['dtype'] == np.uint8:
            output_scale, output_zero_point = output_details[0]['quantization']
            output_data = (output_data.astype(np.float32) - output_zero_point) * output_scale
        
        predicted_class = np.argmax(output_data)
        true_class = test_labels[i]
        
        if predicted_class == true_class:
            correct += 1
    
    accuracy = correct / num_test_samples
    avg_inference_time = np.mean(inference_times)
    
    print(f"\nTFLite Model Performance:")
    print(f"  Accuracy: {accuracy*100:.2f}%")
    print(f"  Average Inference Time: {avg_inference_time:.2f} ms")
    print(f"  Inference Speed: {1000/avg_inference_time:.1f} FPS")
    
    return accuracy, avg_inference_time

# ============================================================================
# PART 7: VISUALIZATION
# ============================================================================

def plot_training_history(history):
    """
    Plots training history.
    """
    fig, axes = plt.subplots(1, 2, figsize=(12, 4))
    
    # Accuracy
    axes[0].plot(history.history['accuracy'], label='Train')
    axes[0].plot(history.history['val_accuracy'], label='Validation')
    axes[0].set_title('Model Accuracy')
    axes[0].set_xlabel('Epoch')
    axes[0].set_ylabel('Accuracy')
    axes[0].legend()
    axes[0].grid(True)
    
    # Loss
    axes[1].plot(history.history['loss'], label='Train')
    axes[1].plot(history.history['val_loss'], label='Validation')
    axes[1].set_title('Model Loss')
    axes[1].set_xlabel('Epoch')
    axes[1].set_ylabel('Loss')
    axes[1].legend()
    axes[1].grid(True)
    
    plt.tight_layout()
    plt.savefig('training_history.png', dpi=150, bbox_inches='tight')
    print("\nTraining plots saved: training_history.png")
    plt.show()

def visualize_predictions(model, x_test, y_test, num_samples=9):
    """
    Visualizes model predictions.
    """
    predictions = model.predict(x_test[:num_samples], verbose=0)
    predicted_classes = np.argmax(predictions, axis=1)
    
    fig, axes = plt.subplots(3, 3, figsize=(10, 10))
    axes = axes.ravel()
    
    for i in range(num_samples):
        axes[i].imshow(x_test[i])
        true_label = CLASS_NAMES[y_test[i][0]]
        pred_label = CLASS_NAMES[predicted_classes[i]]
        confidence = predictions[i][predicted_classes[i]] * 100
        
        color = 'green' if pred_label == true_label else 'red'
        axes[i].set_title(f'True: {true_label}\nPred: {pred_label}\n({confidence:.1f}%)', 
                         color=color, fontsize=9)
        axes[i].axis('off')
    
    plt.tight_layout()
    plt.savefig('predictions.png', dpi=150, bbox_inches='tight')
    print("Prediction visualizations saved: predictions.png")
    plt.show()

# ============================================================================
# MAIN EXECUTION
# ============================================================================

def main():
    """
    Main execution function.
    """
    print("="*60)
    print("EDGE AI PROTOTYPE: RECYCLABLE ITEMS CLASSIFIER")
    print("="*60)
    
    # 1. Load data
    x_train, y_train, x_test, y_test, num_classes = create_sample_dataset()
    
    # Split training data for validation
    x_train, x_val, y_train, y_val = train_test_split(
        x_train, y_train, test_size=0.15, random_state=42
    )
    
    print(f"\nDataset Summary:")
    print(f"  Training samples: {len(x_train)}")
    print(f"  Validation samples: {len(x_val)}")
    print(f"  Test samples: {len(x_test)}")
    print(f"  Number of classes: {num_classes}")
    print(f"  Image shape: {x_train.shape[1:]}")
    
    # 2. Build model
    model = build_custom_lightweight_model(
        input_shape=x_train.shape[1:],
        num_classes=num_classes
    )
    
    # 3. Train model
    history = train_model(model, x_train, y_train, x_val, y_val, epochs=15)
    
    # 4. Evaluate original model
    test_accuracy, predictions = evaluate_model(model, x_test, y_test)
    
    # 5. Visualize results
    plot_training_history(history)
    visualize_predictions(model, x_test, y_test)
    
    # 6. Convert to TFLite
    tflite_model = convert_to_tflite(model, representative_data=x_train[:100])
    
    # 7. Save TFLite model
    file_size = save_tflite_model(tflite_model)
    
    # 8. Test TFLite model
    tflite_accuracy, inference_time = test_tflite_model(tflite_model, x_test, y_test)
    
    # 9. Summary comparison
    print("\n" + "="*60)
    print("FINAL COMPARISON SUMMARY")
    print("="*60)
    print(f"\nOriginal Model:")
    print(f"  Accuracy: {test_accuracy*100:.2f}%")
    print(f"  Model size: ~{model.count_params() * 4 / 1024:.2f} KB (float32)")
    
    print(f"\nTFLite Model:")
    print(f"  Accuracy: {tflite_accuracy*100:.2f}%")
    print(f"  Model size: {file_size:.2f} KB")
    print(f"  Inference time: {inference_time:.2f} ms")
    print(f"  Size reduction: {(1 - file_size/(model.count_params() * 4 / 1024))*100:.1f}%")
    
    print("\n" + "="*60)
    print("EDGE AI BENEFITS FOR REAL-TIME APPLICATIONS")
    print("="*60)
    print("""
1. ULTRA-LOW LATENCY:
   - Cloud inference: 200-500ms (network + processing)
   - Edge inference: 15-50ms (local processing only)
   - Benefit: 10x faster response for real-time sorting

2. PRIVACY PRESERVATION:
   - No image data transmitted to cloud
   - Processing happens on-device
   - GDPR/privacy compliant by design

3. OFFLINE OPERATION:
   - Works without internet connectivity
   - Reliable in remote recycling facilities
   - No dependency on cloud availability

4. COST EFFICIENCY:
   - No cloud API costs per inference
   - Reduced bandwidth requirements
   - Scales without infrastructure costs

5. ENERGY EFFICIENCY:
   - Optimized for low-power devices
   - Can run on battery-powered systems
   - Sustainable for continuous operation
    """)
    
    print("\nEdge AI prototype completed successfully!")
    print("Files generated:")
    print("  - recyclable_classifier.tflite")
    print("  - training_history.png")
    print("  - predictions.png")

if __name__ == "__main__":
    main()