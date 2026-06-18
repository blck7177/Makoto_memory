import * as THREE from 'three'
import { FBXLoader } from 'three/examples/jsm/loaders/FBXLoader'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader'
import { VRM, VRMLoaderPlugin } from '@pixiv/three-vrm'
import fs from 'fs/promises'
import path from 'path'
import { fileURLToPath } from 'url'

const __filename = fileURLToPath(import.meta.url)
const __dirname = path.dirname(__filename)

interface BoneInfo {
  name: string
  position: { x: number; y: number; z: number }
  rotation: { x: number; y: number; z: number }
  children: string[]
  parent: string | null
}

interface SkeletonAnalysis {
  fileName: string
  fileType: string
  totalBones: number
  rootBone: string | null
  boneHierarchy: BoneInfo[]
  humanoidBones?: Record<string, string> // For VRM humanoid mapping
  animationTracks?: string[] // For VRMA animation tracks
}

class BoneAnalyzer {
  private loader: THREE.Loader
  private gltfLoader: GLTFLoader

  constructor() {
    this.gltfLoader = new GLTFLoader()
    this.loader = new FBXLoader()
  }

  async analyzeFBX(filePath: string): Promise<SkeletonAnalysis> {
    const fbxLoader = new FBXLoader()
    const fileBuffer = await fs.readFile(filePath)
    const arrayBuffer = fileBuffer.buffer.slice(
      fileBuffer.byteOffset,
      fileBuffer.byteOffset + fileBuffer.byteLength
    )
    
    return new Promise((resolve, reject) => {
      fbxLoader.load(
        filePath,
        (object) => {
          const analysis = this.extractBonesFromObject(object, path.basename(filePath), 'FBX')
          resolve(analysis)
        },
        undefined,
        reject
      )
    })
  }

  async analyzeVRM(filePath: string): Promise<SkeletonAnalysis> {
    const loader = new GLTFLoader()
    loader.register((parser) => new VRMLoaderPlugin(parser))
    
    return new Promise((resolve, reject) => {
      loader.load(
        filePath,
        (gltf) => {
          const vrm = gltf.userData.vrm as VRM
          const analysis = this.extractBonesFromObject(
            gltf.scene,
            path.basename(filePath),
            'VRM'
          )
          
          // Add VRM-specific humanoid bone mapping
          if (vrm?.humanoid) {
            analysis.humanoidBones = {}
            const humanBones = vrm.humanoid.humanBones
            Object.entries(humanBones).forEach(([key, value]) => {
              if (value?.node) {
                const bone = gltf.scene.getObjectByProperty('uuid', value.node.uuid)
                if (bone) {
                  analysis.humanoidBones![key] = bone.name
                }
              }
            })
          }
          
          resolve(analysis)
        },
        undefined,
        reject
      )
    })
  }

  async analyzeVRMA(filePath: string): Promise<SkeletonAnalysis> {
    // VRMA files are essentially GLTF files with animation data
    const loader = new GLTFLoader()
    
    return new Promise((resolve, reject) => {
      loader.load(
        filePath,
        (gltf) => {
          const analysis: SkeletonAnalysis = {
            fileName: path.basename(filePath),
            fileType: 'VRMA',
            totalBones: 0,
            rootBone: null,
            boneHierarchy: [],
            animationTracks: []
          }
          
          // Extract animation tracks from VRMA
          if (gltf.animations && gltf.animations.length > 0) {
            gltf.animations.forEach((animation) => {
              animation.tracks.forEach((track) => {
                const trackName = track.name
                if (!analysis.animationTracks!.includes(trackName)) {
                  analysis.animationTracks!.push(trackName)
                }
              })
            })
          }
          
          // If there's a skeleton in the scene, extract it
          if (gltf.scene) {
            const boneAnalysis = this.extractBonesFromObject(
              gltf.scene,
              path.basename(filePath),
              'VRMA'
            )
            analysis.boneHierarchy = boneAnalysis.boneHierarchy
            analysis.totalBones = boneAnalysis.totalBones
            analysis.rootBone = boneAnalysis.rootBone
          }
          
          resolve(analysis)
        },
        undefined,
        reject
      )
    })
  }

  private extractBonesFromObject(
    object: THREE.Object3D,
    fileName: string,
    fileType: string
  ): SkeletonAnalysis {
    const bones: BoneInfo[] = []
    const boneMap = new Map<string, BoneInfo>()
    let rootBone: string | null = null

    // Find all bones in the hierarchy
    object.traverse((child) => {
      if (child instanceof THREE.Bone || child.type === 'Bone') {
        const boneInfo: BoneInfo = {
          name: child.name || `Bone_${child.id}`,
          position: {
            x: child.position.x,
            y: child.position.y,
            z: child.position.z
          },
          rotation: {
            x: child.rotation.x,
            y: child.rotation.y,
            z: child.rotation.z
          },
          children: child.children
            .filter(c => c instanceof THREE.Bone || c.type === 'Bone')
            .map(c => c.name || `Bone_${c.id}`),
          parent: child.parent && (child.parent instanceof THREE.Bone || child.parent.type === 'Bone')
            ? child.parent.name || `Bone_${child.parent.id}`
            : null
        }

        bones.push(boneInfo)
        boneMap.set(boneInfo.name, boneInfo)

        // Find root bone
        if (!boneInfo.parent) {
          rootBone = boneInfo.name
        }
      }
    })

    return {
      fileName,
      fileType,
      totalBones: bones.length,
      rootBone,
      boneHierarchy: bones
    }
  }

  printComparison(analyses: SkeletonAnalysis[]) {
    console.log('\n' + '='.repeat(80))
    console.log('BONE STRUCTURE COMPARISON')
    console.log('='.repeat(80) + '\n')

    // Summary table
    console.log('SUMMARY:')
    console.log('-'.repeat(80))
    console.table(
      analyses.map(a => ({
        File: a.fileName,
        Type: a.fileType,
        'Total Bones': a.totalBones,
        'Root Bone': a.rootBone || 'N/A',
        'Has Humanoid Map': a.humanoidBones ? 'Yes' : 'No',
        'Animation Tracks': a.animationTracks ? a.animationTracks.length : 0
      }))
    )

    // Detailed bone hierarchy for each file
    analyses.forEach(analysis => {
      console.log('\n' + '='.repeat(80))
      console.log(`FILE: ${analysis.fileName} (${analysis.fileType})`)
      console.log('='.repeat(80))

      if (analysis.totalBones === 0) {
        console.log('No bones found in this file.')
      } else {
        console.log(`\nBONE HIERARCHY (${analysis.totalBones} bones):\n`)
        this.printBoneTree(analysis.boneHierarchy, analysis.rootBone)
      }

      if (analysis.humanoidBones) {
        console.log('\nHUMANOID BONE MAPPING:')
        console.log('-'.repeat(40))
        Object.entries(analysis.humanoidBones).forEach(([humanBone, actualBone]) => {
          console.log(`  ${humanBone.padEnd(20)} → ${actualBone}`)
        })
      }

      if (analysis.animationTracks && analysis.animationTracks.length > 0) {
        console.log('\nANIMATION TRACKS:')
        console.log('-'.repeat(40))
        analysis.animationTracks.slice(0, 10).forEach(track => {
          console.log(`  - ${track}`)
        })
        if (analysis.animationTracks.length > 10) {
          console.log(`  ... and ${analysis.animationTracks.length - 10} more tracks`)
        }
      }
    })

    // Bone name comparison
    this.compareBoneNames(analyses)
  }

  private printBoneTree(bones: BoneInfo[], rootName: string | null, indent = '') {
    if (!rootName) {
      // If no root found, print all parentless bones
      bones.filter(b => !b.parent).forEach(bone => {
        this.printBoneNode(bone, bones, indent)
      })
    } else {
      const rootBone = bones.find(b => b.name === rootName)
      if (rootBone) {
        this.printBoneNode(rootBone, bones, indent)
      }
    }
  }

  private printBoneNode(bone: BoneInfo, allBones: BoneInfo[], indent: string) {
    console.log(`${indent}├─ ${bone.name}`)
    const childBones = allBones.filter(b => b.parent === bone.name)
    childBones.forEach((child, index) => {
      const isLast = index === childBones.length - 1
      const newIndent = indent + (isLast ? '   ' : '│  ')
      this.printBoneNode(child, allBones, newIndent)
    })
  }

  private compareBoneNames(analyses: SkeletonAnalysis[]) {
    console.log('\n' + '='.repeat(80))
    console.log('BONE NAME COMPARISON')
    console.log('='.repeat(80) + '\n')

    // Collect all unique bone names
    const allBoneNames = new Set<string>()
    const bonesByFile = new Map<string, Set<string>>()

    analyses.forEach(analysis => {
      const fileNames = new Set<string>()
      analysis.boneHierarchy.forEach(bone => {
        allBoneNames.add(bone.name)
        fileNames.add(bone.name)
      })
      bonesByFile.set(analysis.fileName, fileNames)
    })

    // Find common bones
    const commonBones = Array.from(allBoneNames).filter(boneName => {
      return analyses.every(analysis => 
        analysis.boneHierarchy.some(bone => bone.name === boneName)
      )
    })

    if (commonBones.length > 0) {
      console.log('COMMON BONES (present in all files):')
      console.log('-'.repeat(40))
      commonBones.forEach(bone => console.log(`  - ${bone}`))
    } else {
      console.log('No common bones found across all files.')
    }

    // Find unique bones per file
    console.log('\nUNIQUE BONES PER FILE:')
    console.log('-'.repeat(40))
    analyses.forEach(analysis => {
      const uniqueBones = analysis.boneHierarchy
        .map(b => b.name)
        .filter(boneName => {
          const otherAnalyses = analyses.filter(a => a.fileName !== analysis.fileName)
          return !otherAnalyses.some(a => 
            a.boneHierarchy.some(bone => bone.name === boneName)
          )
        })

      if (uniqueBones.length > 0) {
        console.log(`\n${analysis.fileName}:`)
        uniqueBones.slice(0, 10).forEach(bone => console.log(`  - ${bone}`))
        if (uniqueBones.length > 10) {
          console.log(`  ... and ${uniqueBones.length - 10} more unique bones`)
        }
      }
    })
  }
}

async function main() {
  const analyzer = new BoneAnalyzer()
  const publicPath = path.join(__dirname, '..', 'public')
  
  const files = [
    { path: path.join(publicPath, 'action', 'Angry.fbx'), type: 'FBX' },
    { path: path.join(publicPath, 'vrma', 'VRMA_01.vrma'), type: 'VRMA' },
    { path: path.join(publicPath, 'vrma', 'VRMA_07.vrma'), type: 'VRMA' },
    { path: path.join(publicPath, 'lapwing.vrm'), type: 'VRM' }
  ]

  const analyses: SkeletonAnalysis[] = []

  for (const file of files) {
    try {
      console.log(`Analyzing ${file.path}...`)
      let analysis: SkeletonAnalysis
      
      switch (file.type) {
        case 'FBX':
          analysis = await analyzer.analyzeFBX(file.path)
          break
        case 'VRM':
          analysis = await analyzer.analyzeVRM(file.path)
          break
        case 'VRMA':
          analysis = await analyzer.analyzeVRMA(file.path)
          break
        default:
          throw new Error(`Unknown file type: ${file.type}`)
      }
      
      analyses.push(analysis)
    } catch (error) {
      console.error(`Error analyzing ${file.path}:`, error)
      // Add empty analysis for failed files
      analyses.push({
        fileName: path.basename(file.path),
        fileType: file.type,
        totalBones: 0,
        rootBone: null,
        boneHierarchy: [],
        animationTracks: []
      })
    }
  }

  analyzer.printComparison(analyses)
}

// Run the analysis
main().catch(console.error)