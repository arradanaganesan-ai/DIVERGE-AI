import React, { useRef } from 'react';
import { Canvas, useFrame } from '@react-three/fiber';
import { Sphere, Line, Html } from '@react-three/drei';
import * as THREE from 'three';
import { AGENT_CONFIGS } from '../../constants';

interface AgentArenaProps {
  activeAgentId?: string;
  onSelectAgent?: (id: string) => void;
  challenges?: Array<{ challenger: string; target: string; severity: string }>;
}

const AGENT_NODES = [
  { id: 'ARCHITECT', name: 'Nexus-Architect', position: [-2.8, 1.4, 0], color: '#8b5cf6' },
  { id: 'OPTIMIZER', name: 'Aether-Optimizer', position: [2.8, 1.4, 0], color: '#06b6d4' },
  { id: 'CRITIC', name: 'Vigil-Critic', position: [-2.2, -1.8, 0], color: '#ec4899' },
  { id: 'INNOVATOR', name: 'Hyperion-Innovator', position: [2.2, -1.8, 0], color: '#3b82f6' },
  { id: 'VALIDATOR', name: 'Aegis-Validator', position: [0, 2.5, 0], color: '#10b981' },
];

function ArenaScene({ activeAgentId, onSelectAgent, challenges = [] }: AgentArenaProps) {
  const groupRef = useRef<THREE.Group>(null!);

  useFrame((_, delta) => {
    if (groupRef.current) {
      groupRef.current.rotation.y += delta * 0.12;
    }
  });

  return (
    <group ref={groupRef}>
      {/* Central Convergence Core */}
      <Sphere args={[0.7, 32, 32]}>
        <meshStandardMaterial
          color="#eab308"
          emissive="#eab308"
          emissiveIntensity={0.5}
          wireframe
          transparent
          opacity={0.4}
        />
      </Sphere>

      {/* Agent Nodes */}
      {AGENT_NODES.map((node) => {
        const isSelected = activeAgentId === node.id;
        return (
          <group key={node.id} position={node.position as [number, number, number]}>
            <Sphere
              args={[isSelected ? 0.45 : 0.35, 32, 32]}
              onClick={(e) => {
                e.stopPropagation();
                onSelectAgent?.(node.id);
              }}
            >
              <meshStandardMaterial
                color={node.color}
                emissive={node.color}
                emissiveIntensity={isSelected ? 1.0 : 0.4}
                roughness={0.2}
                metalness={0.8}
              />
            </Sphere>

            {/* Orbiting ring */}
            <mesh rotation={[Math.PI / 2, 0, 0]}>
              <ringGeometry args={[0.5, 0.55, 32]} />
              <meshBasicMaterial color={node.color} side={THREE.DoubleSide} transparent opacity={0.6} />
            </mesh>

            {/* Floating label */}
            <Html distanceFactor={10} position={[0, -0.6, 0]} center>
              <div
                className={`text-[10px] tracking-widest font-mono uppercase px-2 py-0.5 rounded whitespace-nowrap cursor-pointer transition-all ${
                  isSelected
                    ? 'bg-space-850 text-white border border-cyber-cyan shadow-glow-cyan'
                    : 'bg-space-900/80 text-gray-400 border border-white/10 hover:text-white'
                }`}
                onClick={() => onSelectAgent?.(node.id)}
              >
                {node.name.split('-')[1]}
              </div>
            </Html>
          </group>
        );
      })}

      {/* Challenge Connection Rays */}
      {AGENT_NODES.map((node, i) => {
        // connect each to next in circle for visual web
        const nextNode = AGENT_NODES[(i + 1) % AGENT_NODES.length];
        return (
          <Line
            key={`line-${node.id}-${nextNode.id}`}
            points={[
              node.position as [number, number, number],
              nextNode.position as [number, number, number],
            ]}
            color="#8b5cf6"
            lineWidth={1}
            transparent
            opacity={0.25}
          />
        );
      })}
    </group>
  );
}

export const AgentArena3D: React.FC<AgentArenaProps> = (props) => {
  return (
    <div className="w-full h-full min-h-[360px] relative rounded-xl overflow-hidden glass-panel">
      <Canvas camera={{ position: [0, 0, 7], fov: 45 }} gl={{ antialias: true, alpha: true }}>
        <ambientLight intensity={0.5} />
        <pointLight position={[10, 10, 10]} intensity={1} color="#8b5cf6" />
        <pointLight position={[-10, -10, 5]} intensity={1} color="#06b6d4" />
        <ArenaScene {...props} />
      </Canvas>
      <div className="absolute top-3 left-4 text-xs font-mono text-gray-400 uppercase tracking-widest pointer-events-none flex items-center space-x-2">
        <span className="w-2 h-2 rounded-full bg-cyber-cyan animate-pulse"></span>
        <span>Interactive Neural Arena (Click nodes to inspect)</span>
      </div>
    </div>
  );
};
