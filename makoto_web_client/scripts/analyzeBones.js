#!/usr/bin/env node

import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

// This script analyzes bone structures in FBX, VRM, and VRMA files

class BoneAnalyzer {
  constructor() {
    this.analyses = [];
  }

  async analyzeFiles() {
    const publicPath = path.join(__dirname, '..', 'public');
    
    const files = [
      { path: path.join(publicPath, 'action', 'Angry.fbx'), type: 'FBX' },
      { path: path.join(publicPath, 'vrma', 'VRMA_01.vrma'), type: 'VRMA' },
      { path: path.join(publicPath, 'vrma', 'VRMA_07.vrma'), type: 'VRMA' },
      { path: path.join(publicPath, 'lapwing.vrm'), type: 'VRM' }
    ];

    console.log('\n' + '='.repeat(80));
    console.log('BONE STRUCTURE ANALYSIS');
    console.log('='.repeat(80) + '\n');

    for (const file of files) {
      await this.analyzeFile(file);
    }

    this.printSummary();
  }

  async analyzeFile(file) {
    console.log(`\nAnalyzing: ${file.path}`);
    console.log('-'.repeat(40));

    if (!fs.existsSync(file.path)) {
      console.log(`❌ File not found: ${file.path}`);
      return;
    }

    const stats = fs.statSync(file.path);
    const analysis = {
      fileName: path.basename(file.path),
      fileType: file.type,
      fileSize: this.formatFileSize(stats.size),
      fileSizeBytes: stats.size,
      analysis: {}
    };

    try {
      switch (file.type) {
        case 'FBX':
          analysis.analysis = await this.analyzeFBXStructure(file.path);
          break;
        case 'VRM':
          analysis.analysis = await this.analyzeGLTFStructure(file.path, 'VRM');
          break;
        case 'VRMA':
          analysis.analysis = await this.analyzeGLTFStructure(file.path, 'VRMA');
          break;
      }
    } catch (error) {
      analysis.analysis = { error: error.message };
    }

    this.analyses.push(analysis);
    this.printFileAnalysis(analysis);
  }

  async analyzeFBXStructure(filePath) {
    // FBX is a binary format, we'll read the header and look for bone-related markers
    const buffer = fs.readFileSync(filePath);
    const result = {
      format: 'FBX Binary',
      markers: [],
      possibleBones: []
    };

    // Convert buffer to string for pattern matching (first 10KB)
    const headerString = buffer.slice(0, 10240).toString('utf8', 0, Math.min(10240, buffer.length));
    
    // Look for common bone names in FBX
    const bonePatterns = [
      /Hips/gi, /Spine/gi, /Chest/gi, /Neck/gi, /Head/gi,
      /Shoulder/gi, /Arm/gi, /Elbow/gi, /Wrist/gi, /Hand/gi,
      /Finger/gi, /Leg/gi, /Knee/gi, /Ankle/gi, /Foot/gi,
      /Toe/gi, /Root/gi, /Pelvis/gi, /Clavicle/gi
    ];

    bonePatterns.forEach(pattern => {
      const matches = headerString.match(pattern);
      if (matches) {
        result.possibleBones.push(...matches);
      }
    });

    // FBX Magic number check
    if (buffer.slice(0, 21).toString() === 'Kaydara FBX Binary  ') {
      result.format = 'FBX Binary (Kaydara)';
    }

    return result;
  }

  async analyzeGLTFStructure(filePath, type) {
    const buffer = fs.readFileSync(filePath);
    const result = {
      format: type,
      gltfVersion: null,
      hasAnimations: false,
      hasSkins: false,
      nodes: [],
      bones: [],
      animations: []
    };

    // Check if it's a GLB (binary GLTF)
    const magic = buffer.readUInt32LE(0);
    if (magic === 0x46546C67) { // 'glTF' in little-endian
      result.format = `${type} (GLB Binary)`;
      
      // Parse GLB header
      const version = buffer.readUInt32LE(4);
      const length = buffer.readUInt32LE(8);
      result.gltfVersion = `${version}.0`;
      
      // Find JSON chunk
      const chunkLength = buffer.readUInt32LE(12);
      const chunkType = buffer.readUInt32LE(16);
      
      if (chunkType === 0x4E4F534A) { // 'JSON' in little-endian
        const jsonString = buffer.slice(20, 20 + chunkLength).toString('utf8');
        try {
          const gltf = JSON.parse(jsonString);
          
          // Extract bone and animation information
          if (gltf.nodes) {
            result.nodes = gltf.nodes.map(node => ({
              name: node.name || 'unnamed',
              hasChildren: node.children ? node.children.length : 0,
              hasMesh: node.mesh !== undefined,
              hasSkin: node.skin !== undefined
            }));
            
            // Filter for likely bones
            result.bones = result.nodes
              .filter(node => {
                const name = node.name.toLowerCase();
                return name.includes('bone') || 
                       name.includes('joint') ||
                       name.includes('hips') ||
                       name.includes('spine') ||
                       name.includes('head') ||
                       name.includes('arm') ||
                       name.includes('leg') ||
                       name.includes('hand') ||
                       name.includes('foot') ||
                       name.includes('shoulder') ||
                       name.includes('neck') ||
                       name.includes('chest') ||
                       name.includes('finger') ||
                       name.includes('toe') ||
                       name.includes('elbow') ||
                       name.includes('knee') ||
                       name.includes('wrist') ||
                       name.includes('ankle') ||
                       node.hasChildren > 0;
              })
              .map(node => node.name);
          }
          
          if (gltf.animations) {
            result.hasAnimations = true;
            result.animations = gltf.animations.map(anim => ({
              name: anim.name || 'unnamed',
              channels: anim.channels ? anim.channels.length : 0,
              samplers: anim.samplers ? anim.samplers.length : 0
            }));
          }
          
          if (gltf.skins) {
            result.hasSkins = true;
            result.skinCount = gltf.skins.length;
            result.skins = gltf.skins.map(skin => ({
              name: skin.name || 'unnamed',
              joints: skin.joints ? skin.joints.length : 0
            }));
          }

          // For VRM, extract humanoid bone mapping
          if (type === 'VRM' && gltf.extensions && gltf.extensions.VRM) {
            const vrm = gltf.extensions.VRM;
            if (vrm.humanoid && vrm.humanoid.humanBones) {
              result.humanoidBones = {};
              vrm.humanoid.humanBones.forEach(bone => {
                if (bone.bone && bone.node !== undefined) {
                  const nodeName = gltf.nodes[bone.node]?.name || `node_${bone.node}`;
                  result.humanoidBones[bone.bone] = nodeName;
                }
              });
            }
          }

          // For VRMA, extract animation metadata
          if (type === 'VRMA' && gltf.extensions && gltf.extensions.VRMC_vrm_animation) {
            result.vrmaMetadata = gltf.extensions.VRMC_vrm_animation;
          }
          
        } catch (e) {
          result.error = `Failed to parse GLTF JSON: ${e.message}`;
        }
      }
    } else {
      // Try to parse as JSON (non-binary GLTF)
      try {
        const gltf = JSON.parse(buffer.toString('utf8'));
        result.format = `${type} (JSON)`;
        // ... same parsing logic as above
      } catch (e) {
        result.error = 'Not a valid GLTF/GLB file';
      }
    }

    return result;
  }

  formatFileSize(bytes) {
    const sizes = ['B', 'KB', 'MB', 'GB'];
    if (bytes === 0) return '0 B';
    const i = Math.floor(Math.log(bytes) / Math.log(1024));
    return Math.round(bytes / Math.pow(1024, i) * 100) / 100 + ' ' + sizes[i];
  }

  printFileAnalysis(analysis) {
    console.log(`📁 File: ${analysis.fileName}`);
    console.log(`📊 Size: ${analysis.fileSize}`);
    console.log(`🏷️  Type: ${analysis.fileType}`);
    
    if (analysis.analysis.error) {
      console.log(`❌ Error: ${analysis.analysis.error}`);
      return;
    }

    const a = analysis.analysis;
    
    if (analysis.fileType === 'FBX') {
      console.log(`📦 Format: ${a.format}`);
      if (a.possibleBones.length > 0) {
        console.log(`🦴 Possible bones found: ${[...new Set(a.possibleBones)].join(', ')}`);
      }
    } else {
      console.log(`📦 Format: ${a.format}`);
      if (a.gltfVersion) {
        console.log(`🔢 GLTF Version: ${a.gltfVersion}`);
      }
      
      if (a.nodes) {
        console.log(`🌳 Total nodes: ${a.nodes.length}`);
      }
      
      if (a.bones && a.bones.length > 0) {
        console.log(`🦴 Identified bones: ${a.bones.length}`);
        console.log(`   Sample bones: ${a.bones.slice(0, 5).join(', ')}${a.bones.length > 5 ? '...' : ''}`);
      }
      
      if (a.skins) {
        console.log(`🎭 Skins: ${a.skinCount}`);
        a.skins.forEach(skin => {
          console.log(`   - ${skin.name}: ${skin.joints} joints`);
        });
      }
      
      if (a.animations && a.animations.length > 0) {
        console.log(`🎬 Animations: ${a.animations.length}`);
        a.animations.slice(0, 3).forEach(anim => {
          console.log(`   - ${anim.name}: ${anim.channels} channels`);
        });
      }
      
      if (a.humanoidBones) {
        console.log(`🚶 VRM Humanoid Bone Mapping:`);
        const importantBones = ['hips', 'spine', 'chest', 'head', 'leftUpperArm', 'rightUpperArm', 'leftLowerArm', 'rightLowerArm'];
        importantBones.forEach(bone => {
          if (a.humanoidBones[bone]) {
            console.log(`   ${bone}: ${a.humanoidBones[bone]}`);
          }
        });
        const totalBones = Object.keys(a.humanoidBones).length;
        if (totalBones > importantBones.length) {
          console.log(`   ... and ${totalBones - importantBones.length} more humanoid bones`);
        }
      }
      
      if (a.vrmaMetadata) {
        console.log(`🎭 VRMA Metadata:`, JSON.stringify(a.vrmaMetadata, null, 2).slice(0, 200) + '...');
      }
    }
  }

  printSummary() {
    console.log('\n' + '='.repeat(80));
    console.log('COMPARISON SUMMARY');
    console.log('='.repeat(80) + '\n');

    // Create comparison table
    const table = [];
    this.analyses.forEach(a => {
      const row = {
        File: a.fileName,
        Type: a.fileType,
        Size: a.fileSize,
        Format: a.analysis.format || 'Unknown'
      };
      
      if (a.analysis.bones) {
        row['Bones'] = a.analysis.bones.length;
      } else if (a.analysis.possibleBones) {
        row['Bones'] = `~${[...new Set(a.analysis.possibleBones)].length}`;
      } else {
        row['Bones'] = 'N/A';
      }
      
      if (a.analysis.animations) {
        row['Animations'] = a.analysis.animations.length;
      } else {
        row['Animations'] = 0;
      }
      
      if (a.analysis.humanoidBones) {
        row['VRM Humanoid'] = '✓';
      } else {
        row['VRM Humanoid'] = '';
      }
      
      table.push(row);
    });

    console.table(table);

    // Find common bone names across files
    const allBones = new Map();
    this.analyses.forEach(a => {
      const bones = a.analysis.bones || [];
      const possibleBones = a.analysis.possibleBones ? [...new Set(a.analysis.possibleBones)] : [];
      const allFileBones = [...bones, ...possibleBones];
      
      allFileBones.forEach(bone => {
        if (!allBones.has(bone)) {
          allBones.set(bone, []);
        }
        allBones.get(bone).push(a.fileName);
      });
    });

    // Find bones that appear in multiple files
    const commonBones = Array.from(allBones.entries())
      .filter(([bone, files]) => files.length > 1)
      .sort((a, b) => b[1].length - a[1].length);

    if (commonBones.length > 0) {
      console.log('\n🔗 Common Bones/Joints (appearing in multiple files):');
      console.log('-'.repeat(40));
      commonBones.slice(0, 10).forEach(([bone, files]) => {
        console.log(`  ${bone}: appears in ${files.length} files`);
      });
    }

    // File format analysis
    console.log('\n📋 File Format Details:');
    console.log('-'.repeat(40));
    this.analyses.forEach(a => {
      if (a.analysis.gltfVersion) {
        console.log(`  ${a.fileName}: GLTF ${a.analysis.gltfVersion} (${a.analysis.format})`);
      } else if (a.analysis.format) {
        console.log(`  ${a.fileName}: ${a.analysis.format}`);
      }
    });
  }
}

// Run the analyzer
const analyzer = new BoneAnalyzer();
analyzer.analyzeFiles().catch(console.error);