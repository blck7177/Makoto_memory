#!/usr/bin/env node

/**
 * VRMA Animation Scanner
 *
 * Scans all .vrma files in public/vrma/ directory and generates a JSON file
 * with metadata including duration for each animation.
 */

const fs = require('fs');
const path = require('path');

/**
 * Parse VRMA file (supports both JSON glTF and binary GLB formats)
 * Returns { gltf, binaryBuffer }
 */
function parseVRMA(buffer) {
  // Check if it's a GLB file (binary format)
  const magic = buffer.toString('utf-8', 0, 4);

  if (magic === 'glTF') {
    // Binary GLB format
    return parseGLB(buffer);
  } else {
    // Try JSON format
    try {
      const jsonString = buffer.toString('utf-8');
      return { gltf: JSON.parse(jsonString), binaryBuffer: null };
    } catch (error) {
      throw new Error('Not a valid VRMA file (neither GLB nor JSON glTF)');
    }
  }
}

/**
 * Parse GLB (binary glTF) file format
 * GLB structure:
 * - 12 byte header: magic (4), version (4), length (4)
 * - JSON chunk: length (4), type (4), data (variable)
 * - BIN chunk (optional): length (4), type (4), data (variable)
 * Returns { gltf, binaryBuffer }
 */
function parseGLB(buffer) {
  const version = buffer.readUInt32LE(4);
  const totalLength = buffer.readUInt32LE(8);

  // Read JSON chunk
  const jsonChunkLength = buffer.readUInt32LE(12);
  const jsonChunkType = buffer.readUInt32LE(16);

  if (jsonChunkType !== 0x4E4F534A) { // "JSON" in ASCII
    throw new Error('Invalid JSON chunk type');
  }

  // Extract JSON data
  const jsonData = buffer.toString('utf-8', 20, 20 + jsonChunkLength);
  const gltf = JSON.parse(jsonData);

  // Read BIN chunk if exists
  let binaryBuffer = null;
  const binChunkStart = 20 + jsonChunkLength;

  if (binChunkStart + 8 < totalLength) {
    const binChunkLength = buffer.readUInt32LE(binChunkStart);
    const binChunkType = buffer.readUInt32LE(binChunkStart + 4);

    if (binChunkType === 0x004E4942) { // "BIN\0" in ASCII
      // Extract binary buffer
      binaryBuffer = buffer.slice(binChunkStart + 8, binChunkStart + 8 + binChunkLength);
    }
  }

  return { gltf, binaryBuffer };
}

/**
 * Get animation duration from glTF data
 */
function getAnimationDuration(gltf, buffer) {
  if (!gltf.animations || gltf.animations.length === 0) {
    return 0;
  }

  // Get the first animation
  const animation = gltf.animations[0];
  let maxTime = 0;

  // Find the maximum time from all samplers
  if (animation.samplers) {
    for (const sampler of animation.samplers) {
      const inputAccessor = gltf.accessors[sampler.input];

      // Try to get max from accessor metadata first
      if (inputAccessor.max && inputAccessor.max.length > 0) {
        const samplerMaxTime = inputAccessor.max[0];
        if (samplerMaxTime > maxTime) {
          maxTime = samplerMaxTime;
        }
      } else if (buffer && inputAccessor.bufferView !== undefined) {
        // If max is not in metadata, read from binary buffer
        const bufferView = gltf.bufferViews[inputAccessor.bufferView];
        const byteOffset = (bufferView.byteOffset || 0) + (inputAccessor.byteOffset || 0);
        const count = inputAccessor.count;

        // Read the last float value (assuming FLOAT/SCALAR for time)
        if (count > 0) {
          const lastValueOffset = byteOffset + (count - 1) * 4; // 4 bytes per float
          const samplerMaxTime = buffer.readFloatLE(lastValueOffset);
          if (samplerMaxTime > maxTime) {
            maxTime = samplerMaxTime;
          }
        }
      }
    }
  }

  return maxTime;
}

/**
 * Main function
 */
function main() {
  console.log('🔍 Scanning VRMA animations...\n');

  const vrmaDir = path.join(__dirname, '../public/vrma');

  // Check if directory exists
  if (!fs.existsSync(vrmaDir)) {
    console.error(`❌ Directory not found: ${vrmaDir}`);
    process.exit(1);
  }

  // Load existing animations.json if it exists
  const outputPath = path.join(vrmaDir, 'animations.json');
  let existingAnimations = new Map();
  if (fs.existsSync(outputPath)) {
    try {
      const existingData = JSON.parse(fs.readFileSync(outputPath, 'utf-8'));
      existingData.forEach(anim => {
        existingAnimations.set(anim.id, {
          chinese_name: anim.chinese_name || '',
          description: anim.description || '',
          tags: anim.tags || []
        });
      });
      console.log(`📄 Loaded existing data for ${existingAnimations.size} animations\n`);
    } catch (error) {
      console.warn('⚠️  Could not load existing animations.json, starting fresh\n');
    }
  }

  // Get all .vrma files
  const files = fs.readdirSync(vrmaDir).filter(f => f.endsWith('.vrma'));

  if (files.length === 0) {
    console.warn('⚠️  No .vrma files found');
    process.exit(0);
  }

  const animations = [];
  let successCount = 0;
  let errorCount = 0;

  // Process each file
  for (const file of files) {
    const filePath = path.join(vrmaDir, file);
    const buffer = fs.readFileSync(filePath);

    try {
      const { gltf, binaryBuffer } = parseVRMA(buffer);
      const duration = getAnimationDuration(gltf, binaryBuffer);
      const id = file.replace('.vrma', '');

      // Use existing data if available, otherwise use defaults
      const existing = existingAnimations.get(id);
      const animData = {
        id: id,
        chinese_name: existing?.chinese_name || '',
        duration: parseFloat(duration.toFixed(2)),
        description: existing?.description || '',
        tags: existing?.tags || []
      };

      animations.push(animData);

      console.log(`✅ ${file.padEnd(30)} → ${duration.toFixed(2)}s`);
      successCount++;

    } catch (error) {
      console.error(`❌ ${file.padEnd(30)} → Error: ${error.message}`);
      errorCount++;
    }
  }

  // Sort by id
  animations.sort((a, b) => a.id.localeCompare(b.id));

  // Generate JSON output
  const output = JSON.stringify(animations, null, 2);
  fs.writeFileSync(outputPath, output, 'utf-8');

  console.log('\n' + '='.repeat(60));
  console.log(`✅ Generated: ${outputPath}`);
  console.log(`📊 Total: ${files.length} files | Success: ${successCount} | Errors: ${errorCount}`);
  console.log('='.repeat(60));

  // Also log a preview
  console.log('\n📄 Preview (first 3 entries):');
  console.log(JSON.stringify(animations.slice(0, 3), null, 2));
}

// Run the script
try {
  main();
} catch (error) {
  console.error('❌ Fatal error:', error);
  process.exit(1);
}
