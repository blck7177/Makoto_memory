#!/usr/bin/env node

import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

class VRMA06Analyzer {
  async analyze() {
    const publicPath = path.join(__dirname, '..', 'public');
    
    const files = [
      { path: path.join(publicPath, 'vrma', 'VRMA_06.vrma'), type: 'VRMA', label: 'VRMA_06' },
      { path: path.join(publicPath, 'vrma', 'VRMA_01.vrma'), type: 'VRMA', label: 'VRMA_01' },
      { path: path.join(publicPath, 'vrma', 'VRMA_07.vrma'), type: 'VRMA', label: 'VRMA_07' },
      { path: path.join(publicPath, 'lapwing.vrm'), type: 'VRM', label: 'VRM_Model' }
    ];

    console.log('\n' + '='.repeat(100));
    console.log('VRMA_06 SPECIFIC BONE ANALYSIS');
    console.log('='.repeat(100) + '\n');

    const results = {};
    
    for (const file of files) {
      const data = await this.extractBoneData(file);
      results[file.label] = data;
    }
    
    // Focus on VRMA_06
    this.compareVRMA06WithModel(results);
  }

  async extractBoneData(file) {
    console.log(`\nAnalyzing: ${file.label}`);
    console.log('-'.repeat(50));

    if (!fs.existsSync(file.path)) {
      console.log(`❌ File not found: ${file.path}`);
      return null;
    }

    const buffer = fs.readFileSync(file.path);
    const result = {
      fileName: path.basename(file.path),
      fileSize: (buffer.length / 1024 / 1024).toFixed(2) + ' MB',
      bones: [],
      humanoidMapping: {},
      animationTracks: [],
      extensions: {}
    };

    // Check if it's a GLB
    const magic = buffer.readUInt32LE(0);
    if (magic !== 0x46546C67) {
      console.log('Not a GLB file');
      return result;
    }

    // Parse GLB
    const version = buffer.readUInt32LE(4);
    const chunkLength = buffer.readUInt32LE(12);
    const chunkType = buffer.readUInt32LE(16);
    
    if (chunkType === 0x4E4F534A) { // JSON chunk
      const jsonString = buffer.slice(20, 20 + chunkLength).toString('utf8');
      
      try {
        const gltf = JSON.parse(jsonString);
        
        // Extract nodes (bones)
        if (gltf.nodes) {
          result.bones = gltf.nodes.map((node, idx) => ({
            index: idx,
            name: node.name || `node_${idx}`,
            hasTranslation: !!node.translation,
            hasRotation: !!node.rotation,
            hasScale: !!node.scale,
            hasChildren: !!(node.children && node.children.length > 0),
            childrenCount: node.children ? node.children.length : 0
          }));
        }
        
        // Extract animations
        if (gltf.animations && gltf.animations.length > 0) {
          gltf.animations.forEach((anim, animIdx) => {
            console.log(`\nAnimation ${animIdx}: ${anim.name || 'unnamed'}`);
            
            const tracks = new Map();
            if (anim.channels) {
              anim.channels.forEach(channel => {
                if (channel.target) {
                  const nodeIdx = channel.target.node;
                  const nodeName = gltf.nodes[nodeIdx]?.name || `node_${nodeIdx}`;
                  const property = channel.target.path || 'unknown';
                  
                  if (!tracks.has(nodeName)) {
                    tracks.set(nodeName, []);
                  }
                  tracks.get(nodeName).push(property);
                }
              });
            }
            
            result.animationTracks = Array.from(tracks.entries()).map(([bone, properties]) => ({
              bone,
              properties: properties.join(', ')
            }));
          });
        }
        
        // Extract VRM extensions
        if (gltf.extensions) {
          result.extensions = Object.keys(gltf.extensions);
          
          // Check for VRM humanoid mapping
          if (gltf.extensions.VRM?.humanoid?.humanBones) {
            gltf.extensions.VRM.humanoid.humanBones.forEach(bone => {
              if (bone.bone && bone.node !== undefined) {
                const nodeName = gltf.nodes[bone.node]?.name || `node_${bone.node}`;
                result.humanoidMapping[bone.bone] = nodeName;
              }
            });
          }
          
          // Check for VRMC_vrm_animation
          if (gltf.extensions.VRMC_vrm_animation) {
            const vrma = gltf.extensions.VRMC_vrm_animation;
            console.log('\n📦 VRMC_vrm_animation extension found:');
            console.log('  specVersion:', vrma.specVersion);
            
            if (vrma.humanoid?.humanBones) {
              console.log('  Humanoid bones defined in VRMA:');
              Object.entries(vrma.humanoid.humanBones).forEach(([humanBone, data]) => {
                if (data.node !== undefined) {
                  const nodeName = gltf.nodes[data.node]?.name || `node_${data.node}`;
                  result.humanoidMapping[humanBone] = nodeName;
                  console.log(`    ${humanBone} → ${nodeName} (node ${data.node})`);
                }
              });
            }
          }
        }
        
      } catch (e) {
        console.error('Failed to parse GLTF JSON:', e.message);
      }
    }
    
    return result;
  }

  compareVRMA06WithModel(results) {
    console.log('\n' + '='.repeat(100));
    console.log('VRMA_06 → VRM MODEL MAPPING ANALYSIS');
    console.log('='.repeat(100));
    
    const vrma06 = results['VRMA_06'];
    const vrmModel = results['VRM_Model'];
    
    if (!vrma06 || !vrmModel) {
      console.log('Missing data for comparison');
      return;
    }
    
    console.log('\n📊 VRMA_06 Overview:');
    console.log(`  File size: ${vrma06.fileSize}`);
    console.log(`  Total bones/nodes: ${vrma06.bones.length}`);
    console.log(`  Animation tracks: ${vrma06.animationTracks.length}`);
    console.log(`  Extensions: ${vrma06.extensions.join(', ')}`);
    
    console.log('\n🦴 VRMA_06 Bone List:');
    vrma06.bones.forEach(bone => {
      console.log(`  [${bone.index}] ${bone.name}`);
    });
    
    console.log('\n🎬 VRMA_06 Animation Tracks:');
    vrma06.animationTracks.forEach(track => {
      console.log(`  ${track.bone}: ${track.properties}`);
    });
    
    console.log('\n🔄 Bone Mapping Strategy:');
    console.log('-'.repeat(50));
    
    // Check if bones match directly
    const directMatches = [];
    const needsMapping = [];
    
    vrma06.animationTracks.forEach(track => {
      const boneName = track.bone;
      const modelBone = vrmModel.bones.find(b => b.name === boneName);
      
      if (modelBone) {
        directMatches.push(boneName);
      } else {
        needsMapping.push(boneName);
      }
    });
    
    console.log(`\n✅ Direct matches: ${directMatches.length}/${vrma06.animationTracks.length}`);
    if (directMatches.length > 0) {
      console.log('  Examples:', directMatches.slice(0, 5).join(', '));
    }
    
    console.log(`\n⚠️ Needs mapping: ${needsMapping.length}/${vrma06.animationTracks.length}`);
    if (needsMapping.length > 0) {
      console.log('  Bones that need mapping:');
      needsMapping.forEach(bone => {
        console.log(`    ${bone} → ?`);
        
        // Try to find similar bones in model
        const suggestions = this.findSimilarBones(bone, vrmModel.bones);
        if (suggestions.length > 0) {
          console.log(`      Suggestions: ${suggestions.slice(0, 3).join(', ')}`);
        }
      });
    }
    
    // Check humanoid mapping
    if (Object.keys(vrma06.humanoidMapping).length > 0) {
      console.log('\n🚶 VRMA_06 Humanoid Mapping:');
      Object.entries(vrma06.humanoidMapping).forEach(([humanBone, nodeName]) => {
        console.log(`  ${humanBone} → ${nodeName}`);
      });
      
      console.log('\n📝 Recommended approach:');
      console.log('  Use VRM humanoid system for retargeting');
      console.log('  The VRMA file contains humanoid bone definitions');
    } else {
      console.log('\n📝 Recommended approach:');
      console.log('  Need to create manual bone name mapping');
      console.log('  Or use pattern matching to find corresponding bones');
    }
    
    // Compare with other VRMA files
    console.log('\n📊 Comparison with other VRMA files:');
    console.log('-'.repeat(50));
    
    ['VRMA_01', 'VRMA_07'].forEach(otherVRMA => {
      const other = results[otherVRMA];
      if (other) {
        const vrma06BoneNames = vrma06.bones.map(b => b.name);
        const otherBoneNames = other.bones.map(b => b.name);
        
        const commonBones = vrma06BoneNames.filter(b => otherBoneNames.includes(b));
        console.log(`\n${otherVRMA}:`);
        console.log(`  Common bones: ${commonBones.length}`);
        if (commonBones.length > 0) {
          console.log(`  Examples: ${commonBones.slice(0, 5).join(', ')}`);
        }
      }
    });
    
    // Final recommendations
    console.log('\n' + '='.repeat(100));
    console.log('💡 SOLUTION RECOMMENDATIONS');
    console.log('='.repeat(100));
    
    if (directMatches.length === vrma06.animationTracks.length) {
      console.log('\n✅ All bones match directly! Animation should work without mapping.');
    } else if (directMatches.length > vrma06.animationTracks.length * 0.5) {
      console.log('\n⚠️ Partial match. Need to map remaining bones:');
      needsMapping.forEach(bone => {
        console.log(`  - Map "${bone}" to appropriate model bone`);
      });
    } else {
      console.log('\n❌ Most bones don\'t match. Need comprehensive remapping.');
      console.log('\nSuggested approach:');
      console.log('1. Use VRM humanoid system if available');
      console.log('2. Create explicit bone name mapping');
      console.log('3. Use pattern matching for similar bone names');
    }
  }
  
  findSimilarBones(targetBone, modelBones) {
    const similar = [];
    const targetLower = targetBone.toLowerCase();
    
    modelBones.forEach(bone => {
      const boneLower = bone.name.toLowerCase();
      
      // Check for partial matches
      if (boneLower.includes(targetLower) || targetLower.includes(boneLower)) {
        similar.push(bone.name);
      } else {
        // Check for common keywords
        const keywords = ['head', 'neck', 'spine', 'chest', 'hip', 'arm', 'leg', 'hand', 'foot', 'shoulder'];
        for (const keyword of keywords) {
          if (targetLower.includes(keyword) && boneLower.includes(keyword)) {
            similar.push(bone.name);
            break;
          }
        }
      }
    });
    
    return similar;
  }
}

// Run the analysis
const analyzer = new VRMA06Analyzer();
analyzer.analyze().catch(console.error);