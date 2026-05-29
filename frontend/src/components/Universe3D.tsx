import { useRef, useMemo, useEffect } from 'react'
import { Canvas, useFrame, useThree } from '@react-three/fiber'
import { OrbitControls, Stars, PerspectiveCamera } from '@react-three/drei'
import * as THREE from 'three'
import { useSwarmStore, type Agent } from '../state/useSwarmStore'

// ─── Agent Entity ────────────────────────────────────────────

function AgentEntity({ agent }: { agent: Agent }) {
  const meshRef = useRef<THREE.Mesh>(null!)
  const glowRef = useRef<THREE.Mesh>(null!)
  const targetPos = useRef(new THREE.Vector3(
    agent.position.x || Math.random() * 10 - 5,
    agent.position.y || Math.random() * 10 - 5,
    agent.position.z || Math.random() * 10 - 5
  ))

  const color = useMemo(() => {
    const emotions: Record<string, string> = {
      joy: '#00ff88',
      fear: '#ff3355',
      focus: '#00d4ff',
      curiosity: '#7c3aed',
      calm: '#e0e0f0',
    }
    return new THREE.Color(emotions[agent.emotion] || '#00d4ff')
  }, [agent.emotion])

  const size = useMemo(() => 0.3 + agent.energy * 0.5, [agent.energy])

  useFrame(() => {
    // Smooth movement
    meshRef.current.position.lerp(targetPos.current, 0.02)

    // Emotion-based behavior
    if (agent.emotion === 'joy') {
      meshRef.current.scale.setScalar(1 + Math.sin(Date.now() * 0.003) * 0.1)
    } else if (agent.emotion === 'fear') {
      meshRef.current.position.x += Math.sin(Date.now() * 0.01) * 0.002
    } else if (agent.emotion === 'curiosity') {
      meshRef.current.rotation.y += 0.02
    }

    // Glow effect
    if (glowRef.current) {
      glowRef.current.scale.setScalar(1 + Math.sin(Date.now() * 0.002) * 0.05)
      glowRef.current.position.copy(meshRef.current.position)
    }
  })

  return (
    <group>
      {/* Glow */}
      <mesh ref={glowRef}>
        <sphereGeometry args={[size * 2, 16, 16]} />
        <meshBasicMaterial
          color={color}
          transparent
          opacity={0.15}
          depthWrite={false}
        />
      </mesh>

      {/* Core sphere */}
      <mesh ref={meshRef}>
        <sphereGeometry args={[size, 16, 16]} />
        <meshStandardMaterial
          color={color}
          emissive={color}
          emissiveIntensity={0.5}
          metalness={0.3}
          roughness={0.4}
        />
      </mesh>
    </group>
  )
}

// ─── Memory Terrain ──────────────────────────────────────────

function MemoryTerrain() {
  const { universe } = useSwarmStore()
  const meshRef = useRef<THREE.Mesh>(null!)

  const geometry = useMemo(() => {
    const geo = new THREE.PlaneGeometry(20, 20, 40, 40)
    geo.rotateX(-Math.PI / 2)
    return geo
  }, [])

  useFrame(() => {
    if (!meshRef.current) return
    const pos = meshRef.current.geometry.attributes.position
    for (let i = 0; i < pos.count; i++) {
      const x = pos.getX(i)
      const y = pos.getZ(i)
      const height = (
        Math.sin(x * universe.terrain.roughness * 0.5 + Date.now() * 0.0001) *
        Math.cos(y * universe.terrain.roughness * 0.5) *
        universe.terrain.height * 0.3
      )
      pos.setY(i, height)
    }
    pos.needsUpdate = true
    meshRef.current.geometry.computeVertexNormals()
  })

  return (
    <mesh ref={meshRef} geometry={geometry}>
      <meshStandardMaterial
        color="#1a1a3e"
        wireframe
        transparent
        opacity={0.3}
      />
    </mesh>
  )
}

// ─── Phenomena Effects ───────────────────────────────────────

function CosmicPhenomena() {
  const { universe } = useSwarmStore()

  return (
    <>
      {universe.phenomena.map((p, i) => {
        if (p.type === 'black_hole') {
          return (
            <mesh key={i} position={p.position}>
              <torusGeometry args={[0.5 + p.intensity, 0.1, 16, 32]} />
              <meshBasicMaterial
                color="#000"
                transparent
                opacity={0.8}
              />
            </mesh>
          )
        }
        if (p.type === 'galaxy') {
          return (
            <mesh key={i} position={p.position}>
              <sphereGeometry args={[0.3 + p.intensity * 0.5, 8, 8]} />
              <meshBasicMaterial
                color="#00d4ff"
                transparent
                opacity={0.2}
              />
            </mesh>
          )
        }
        return null
      })}
    </>
  )
}

// ─── Connection Lines ────────────────────────────────────────

function SwarmConnections({ agents }: { agents: Agent[] }) {
  const lineRef = useRef<THREE.LineSegments>(null!)

  const positions = useMemo(() => {
    const pairs: number[] = []
    for (let i = 0; i < agents.length; i++) {
      for (let j = i + 1; j < agents.length; j++) {
        const a = agents[i].position
        const b = agents[j].position
        pairs.push(a.x || 0, a.y || 0, a.z || 0)
        pairs.push(b.x || 0, b.y || 0, b.z || 0)
      }
    }
    return new Float32Array(pairs)
  }, [agents])

  return (
    <lineSegments ref={lineRef}>
      <bufferGeometry>
        <bufferAttribute
          attach="attributes-position"
          count={positions.length / 3}
          array={positions}
          itemSize={3}
        />
      </bufferGeometry>
      <lineBasicMaterial color="#00d4ff" transparent opacity={0.1} />
    </lineSegments>
  )
}

// ─── Auto Camera ─────────────────────────────────────────────

function CameraController() {
  const { camera } = useThree()
  const { agents } = useSwarmStore()

  useFrame(() => {
    if (agents.length > 0) {
      // Orbit around the swarm center
      const time = Date.now() * 0.0001
      const radius = 12
      camera.position.x = Math.sin(time) * radius
      camera.position.z = Math.cos(time) * radius
      camera.position.y = 5
      camera.lookAt(0, 0, 0)
    }
  })

  return null
}

// ─── Main Universe Component ─────────────────────────────────

export function Universe3D() {
  const { agents, universe } = useSwarmStore()

  return (
    <div className="w-full h-full relative">
      <Canvas dpr={[1, 2]} gl={{ antialias: true, alpha: true }}>
        <PerspectiveCamera makeDefault position={[10, 6, 10]} fov={60} />

        {/* Lighting */}
        <ambientLight intensity={0.3} />
        <directionalLight position={[10, 10, 10]} intensity={0.5} />
        <pointLight position={[0, 5, 0]} intensity={0.3} color="#00d4ff" />

        {/* Background stars */}
        <Stars radius={50} depth={50} count={2000} factor={4} fade speed={0.5} />

        {/* Universe elements */}
        <MemoryTerrain />
        <CosmicPhenomena />

        {/* Agents */}
        {agents.map((agent) => (
          <AgentEntity key={agent.id} agent={agent} />
        ))}

        {/* Swarm connections */}
        <SwarmConnections agents={agents} />

        {/* Camera */}
        <CameraController />
        <OrbitControls enableZoom={true} enablePan={false} />
      </Canvas>

      {/* Universe Info Overlay */}
      <div className="absolute top-4 left-4 glass-panel p-3 text-xs font-mono space-y-1">
        <div className="text-jarvis-accent font-semibold mb-2">Universe State</div>
        <div className="flex justify-between gap-4">
          <span className="text-jarvis-dim">Emotion</span>
          <span className="capitalize">{universe.emotion}</span>
        </div>
        <div className="flex justify-between gap-4">
          <span className="text-jarvis-dim">Gravity</span>
          <span>{universe.gravity.toFixed(3)}</span>
        </div>
        <div className="flex justify-between gap-4">
          <span className="text-jarvis-dim">Chaos</span>
          <span>{(universe.chaos * 100).toFixed(0)}%</span>
        </div>
        <div className="flex justify-between gap-4">
          <span className="text-jarvis-dim">Stability</span>
          <span>{(universe.stability * 100).toFixed(0)}%</span>
        </div>
        <div className="flex justify-between gap-4">
          <span className="text-jarvis-dim">Agents</span>
          <span>{agents.length}</span>
        </div>
      </div>
    </div>
  )
}
