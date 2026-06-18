#!/usr/bin/env node

import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

class BoneMappingAnalyzer {
  constructor() {
    this.fileData = [];
    this.allBoneNames = new Set();
    this.boneMatrix = {};
  }

  async analyzeFiles() {
    const publicPath = path.join(__dirname, '..', 'public');
    
    const files = [
      { path: path.join(publicPath, 'action', 'Angry.fbx'), type: 'FBX', label: 'FBX_Angry' },
      { path: path.join(publicPath, 'vrma', 'VRMA_01.vrma'), type: 'VRMA', label: 'VRMA_01' },
      { path: path.join(publicPath, 'vrma', 'VRMA_07.vrma'), type: 'VRMA', label: 'VRMA_07' },
      { path: path.join(publicPath, 'lapwing.vrm'), type: 'VRM', label: 'VRM_Model' }
    ];

    console.log('\n' + '='.repeat(100));
    console.log('COMPREHENSIVE BONE MAPPING ANALYSIS');
    console.log('='.repeat(100) + '\n');

    // Extract bones from each file
    for (const file of files) {
      const bones = await this.extractAllBones(file);
      this.fileData.push({
        ...file,
        bones: bones
      });
    }

    // Build comparison matrix
    this.buildComparisonMatrix();
    
    // Print results
    this.printDetailedAnalysis();
    this.printComparisonMatrix();
    this.printBoneMappingRecommendations();
  }

  async extractAllBones(file) {
    console.log(`Extracting bones from: ${file.label}`);
    
    if (!fs.existsSync(file.path)) {
      console.log(`❌ File not found: ${file.path}`);
      return { all: [], humanoid: {}, animations: {} };
    }

    const result = {
      all: [],           // All bone/node names
      humanoid: {},      // VRM humanoid mapping
      animations: {},    // Animation channel targets
      hierarchy: {}      // Parent-child relationships
    };

    try {
      if (file.type === 'FBX') {
        result.all = await this.extractFBXBones(file.path);
      } else {
        const gltfData = await this.extractGLTFData(file.path, file.type);
        result.all = gltfData.allNodes;
        result.humanoid = gltfData.humanoid;
        result.animations = gltfData.animations;
        result.hierarchy = gltfData.hierarchy;
      }
    } catch (error) {
      console.error(`Error processing ${file.label}: ${error.message}`);
    }

    // Add all bone names to the global set
    result.all.forEach(name => this.allBoneNames.add(name));
    
    return result;
  }

  async extractFBXBones(filePath) {
    const buffer = fs.readFileSync(filePath);
    const bones = new Set();
    
    // Try to extract strings that look like bone names from the FBX file
    // FBX is complex binary, so we'll do pattern matching on readable parts
    let currentString = '';
    for (let i = 0; i < Math.min(buffer.length, 500000); i++) {
      const byte = buffer[i];
      if (byte >= 32 && byte <= 126) { // Printable ASCII
        currentString += String.fromCharCode(byte);
        if (currentString.length > 100) {
          currentString = currentString.slice(-50);
        }
      } else {
        if (currentString.length > 2) {
          // Check if this looks like a bone name
          const potentialBones = currentString.match(/\b(mixamorig[:\w]+|[A-Z][a-z]*(?:_[A-Z][a-z]*)*|Bip\d+_\w+|J_\w+|Bone\w*|joint\w*|\w*(?:Head|Neck|Spine|Hips|Chest|Shoulder|Arm|Hand|Finger|Leg|Foot|Toe|Elbow|Knee|Wrist|Ankle|Root|Pelvis|Clavicle)\w*)\b/gi);
          if (potentialBones) {
            potentialBones.forEach(bone => {
              if (bone.length > 2 && bone.length < 50) {
                bones.add(bone);
              }
            });
          }
        }
        currentString = '';
      }
    }
    
    return Array.from(bones);
  }

  async extractGLTFData(filePath, type) {
    const buffer = fs.readFileSync(filePath);
    const result = {
      allNodes: [],
      humanoid: {},
      animations: {},
      hierarchy: {}
    };

    // Check if it's a GLB (binary GLTF)
    const magic = buffer.readUInt32LE(0);
    if (magic !== 0x46546C67) {
      throw new Error('Not a valid GLB file');
    }

    // Parse GLB header
    const version = buffer.readUInt32LE(4);
    const length = buffer.readUInt32LE(8);
    
    // Find JSON chunk
    const chunkLength = buffer.readUInt32LE(12);
    const chunkType = buffer.readUInt32LE(16);
    
    if (chunkType === 0x4E4F534A) { // 'JSON'
      const jsonString = buffer.slice(20, 20 + chunkLength).toString('utf8');
      const gltf = JSON.parse(jsonString);
      
      // Extract ALL node names
      if (gltf.nodes) {
        gltf.nodes.forEach((node, index) => {
          const nodeName = node.name || `node_${index}`;
          result.allNodes.push(nodeName);
          
          // Build hierarchy
          if (node.children) {
            result.hierarchy[nodeName] = node.children.map(childIdx => 
              gltf.nodes[childIdx]?.name || `node_${childIdx}`
            );
          }
        });
      }
      
      // Extract animation targets
      if (gltf.animations) {
        gltf.animations.forEach((anim, animIndex) => {
          const animName = anim.name || `animation_${animIndex}`;
          result.animations[animName] = new Set();
          
          if (anim.channels) {
            anim.channels.forEach(channel => {
              if (channel.target && channel.target.node !== undefined) {
                const targetNode = gltf.nodes[channel.target.node];
                if (targetNode) {
                  const nodeName = targetNode.name || `node_${channel.target.node}`;
                  result.animations[animName].add(nodeName);
                }
              }
            });
          }
          
          // Convert Set to Array for easier handling
          result.animations[animName] = Array.from(result.animations[animName]);
        });
      }
      
      // Extract VRM humanoid mapping
      if (type === 'VRM' && gltf.extensions?.VRM?.humanoid?.humanBones) {
        gltf.extensions.VRM.humanoid.humanBones.forEach(mapping => {
          if (mapping.bone && mapping.node !== undefined) {
            const nodeName = gltf.nodes[mapping.node]?.name || `node_${mapping.node}`;
            result.humanoid[mapping.bone] = nodeName;
          }
        });
      }
      
      // Extract VRMA humanoid references
      if (type === 'VRMA' && gltf.extensions?.VRMC_vrm_animation?.humanoid?.humanBones) {
        const humanBones = gltf.extensions.VRMC_vrm_animation.humanoid.humanBones;
        Object.entries(humanBones).forEach(([humanBone, data]) => {
          if (data.node !== undefined) {
            const nodeName = gltf.nodes[data.node]?.name || `node_${data.node}`;
            result.humanoid[humanBone] = nodeName;
          }
        });
      }
    }
    
    return result;
  }

  buildComparisonMatrix() {
    // Initialize matrix
    this.allBoneNames.forEach(boneName => {
      this.boneMatrix[boneName] = {};
      this.fileData.forEach(file => {
        this.boneMatrix[boneName][file.label] = file.bones.all.includes(boneName);
      });
    });
  }

  printDetailedAnalysis() {
    console.log('\n' + '='.repeat(100));
    console.log('DETAILED BONE LISTS PER FILE');
    console.log('='.repeat(100));

    this.fileData.forEach(file => {
      console.log(`\n${file.label} (${file.type}):`);
      console.log('-'.repeat(50));
      
      console.log(`Total bones/nodes: ${file.bones.all.length}`);
      
      // Print first 20 bones alphabetically
      const sortedBones = [...file.bones.all].sort();
      console.log('\nAll Bones/Nodes (alphabetical):');
      sortedBones.slice(0, 30).forEach(bone => {
        console.log(`  - ${bone}`);
      });
      if (sortedBones.length > 30) {
        console.log(`  ... and ${sortedBones.length - 30} more`);
      }
      
      // Print humanoid mapping if exists
      if (Object.keys(file.bones.humanoid).length > 0) {
        console.log('\nHumanoid Bone Mapping:');
        Object.entries(file.bones.humanoid).forEach(([humanBone, actualBone]) => {
          console.log(`  ${humanBone.padEnd(20)} → ${actualBone}`);
        });
      }
      
      // Print animation targets if exists
      if (Object.keys(file.bones.animations).length > 0) {
        console.log('\nAnimation Targets:');
        Object.entries(file.bones.animations).forEach(([animName, targets]) => {
          console.log(`  ${animName}: ${targets.length} bones`);
          targets.slice(0, 5).forEach(target => {
            console.log(`    - ${target}`);
          });
          if (targets.length > 5) {
            console.log(`    ... and ${targets.length - 5} more`);
          }
        });
      }
    });
  }

  printComparisonMatrix() {
    console.log('\n' + '='.repeat(100));
    console.log('BONE NAME COMPARISON MATRIX');
    console.log('='.repeat(100));
    
    // Create header
    const headers = ['Bone Name', ...this.fileData.map(f => f.label)];
    const colWidths = headers.map(h => Math.max(h.length, 12));
    
    // Print header
    console.log('\n' + headers.map((h, i) => h.padEnd(colWidths[i])).join(' | '));
    console.log('-'.repeat(colWidths.reduce((a, b) => a + b + 3, 0)));
    
    // Sort bones by how many files they appear in
    const sortedBones = Object.entries(this.boneMatrix)
      .sort((a, b) => {
        const countA = Object.values(a[1]).filter(v => v).length;
        const countB = Object.values(b[1]).filter(v => v).length;
        return countB - countA;
      });
    
    // Print matrix (first 50 most common bones)
    sortedBones.slice(0, 50).forEach(([boneName, filePresence]) => {
      const row = [
        boneName.slice(0, colWidths[0] - 1).padEnd(colWidths[0]),
        ...this.fileData.map((f, i) => {
          const present = filePresence[f.label];
          return (present ? '✓' : '-').padEnd(colWidths[i + 1]);
        })
      ];
      console.log(row.join(' | '));
    });
    
    if (sortedBones.length > 50) {
      console.log(`\n... and ${sortedBones.length - 50} more bones`);
    }
    
    // Statistics
    console.log('\n' + '='.repeat(100));
    console.log('STATISTICS');
    console.log('='.repeat(100));
    
    // Bones present in all files
    const commonBones = sortedBones.filter(([_, presence]) => 
      Object.values(presence).every(v => v)
    );
    
    console.log(`\nBones present in ALL files: ${commonBones.length}`);
    if (commonBones.length > 0) {
      console.log('Common bones:');
      commonBones.slice(0, 10).forEach(([name]) => {
        console.log(`  - ${name}`);
      });
    }
    
    // Unique bones per file
    console.log('\nUnique bones per file:');
    this.fileData.forEach(file => {
      const uniqueBones = file.bones.all.filter(bone => {
        const presence = this.boneMatrix[bone];
        return Object.entries(presence).filter(([k, v]) => v).length === 1;
      });
      console.log(`  ${file.label}: ${uniqueBones.length} unique bones`);
      if (uniqueBones.length > 0) {
        uniqueBones.slice(0, 5).forEach(bone => {
          console.log(`    - ${bone}`);
        });
        if (uniqueBones.length > 5) {
          console.log(`    ... and ${uniqueBones.length - 5} more`);
        }
      }
    });
  }

  printBoneMappingRecommendations() {
    console.log('\n' + '='.repeat(100));
    console.log('BONE MAPPING RECOMMENDATIONS');
    console.log('='.repeat(100));
    
    // Find potential mappings between animation files and model
    const modelFile = this.fileData.find(f => f.type === 'VRM');
    const animationFiles = this.fileData.filter(f => f.type === 'VRMA' || f.type === 'FBX');
    
    if (!modelFile) {
      console.log('No VRM model file found for mapping.');
      return;
    }
    
    console.log(`\nModel: ${modelFile.label}`);
    console.log('Animation Files: ' + animationFiles.map(f => f.label).join(', '));
    
    animationFiles.forEach(animFile => {
      console.log(`\n${animFile.label} → ${modelFile.label} Mapping Analysis:`);
      console.log('-'.repeat(50));
      
      // Count exact matches
      const exactMatches = animFile.bones.all.filter(bone => 
        modelFile.bones.all.includes(bone)
      );
      
      console.log(`Exact name matches: ${exactMatches.length}/${animFile.bones.all.length}`);
      if (exactMatches.length > 0) {
        console.log('Sample exact matches:');
        exactMatches.slice(0, 10).forEach(bone => {
          console.log(`  ✓ ${bone}`);
        });
      }
      
      // Find bones that don't match
      const noMatch = animFile.bones.all.filter(bone => 
        !modelFile.bones.all.includes(bone)
      );
      
      if (noMatch.length > 0) {
        console.log(`\nNo direct match (${noMatch.length} bones):`);
        noMatch.slice(0, 10).forEach(bone => {
          // Try to find similar bones in model
          const similar = this.findSimilarBones(bone, modelFile.bones.all);
          if (similar.length > 0) {
            console.log(`  ✗ ${bone} → Possible: ${similar.slice(0, 3).join(', ')}`);
          } else {
            console.log(`  ✗ ${bone} → No similar bone found`);
          }
        });
        if (noMatch.length > 10) {
          console.log(`  ... and ${noMatch.length - 10} more`);
        }
      }
      
      // Check if humanoid mapping could help
      if (Object.keys(animFile.bones.humanoid).length > 0 && Object.keys(modelFile.bones.humanoid).length > 0) {
        console.log('\nHumanoid bone mapping compatibility:');
        const animHumanoid = Object.keys(animFile.bones.humanoid);
        const modelHumanoid = Object.keys(modelFile.bones.humanoid);
        const commonHumanoid = animHumanoid.filter(h => modelHumanoid.includes(h));
        console.log(`  Common humanoid bones: ${commonHumanoid.length}`);
        if (commonHumanoid.length > 0) {
          console.log('  Mappable via humanoid:');
          commonHumanoid.slice(0, 5).forEach(humanBone => {
            console.log(`    ${humanBone}: ${animFile.bones.humanoid[humanBone]} → ${modelFile.bones.humanoid[humanBone]}`);
          });
        }
      }
    });
  }

  findSimilarBones(boneName, boneList) {
    const similar = [];
    const lowerBone = boneName.toLowerCase();
    
    // Extract key parts from bone name
    const keyParts = ['head', 'neck', 'spine', 'chest', 'hip', 'shoulder', 'arm', 'elbow', 
                      'wrist', 'hand', 'finger', 'leg', 'knee', 'ankle', 'foot', 'toe', 
                      'left', 'right', 'upper', 'lower'];
    
    const foundParts = keyParts.filter(part => lowerBone.includes(part));
    
    if (foundParts.length > 0) {
      boneList.forEach(candidate => {
        const lowerCandidate = candidate.toLowerCase();
        const matchCount = foundParts.filter(part => lowerCandidate.includes(part)).length;
        if (matchCount > 0) {
          similar.push({ name: candidate, score: matchCount });
        }
      });
      
      // Sort by match score
      similar.sort((a, b) => b.score - a.score);
      return similar.map(s => s.name);
    }
    
    return [];
  }
}

// Run the analyzer
const analyzer = new BoneMappingAnalyzer();
analyzer.analyzeFiles().catch(console.error);