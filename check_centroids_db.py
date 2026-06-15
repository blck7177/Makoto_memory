#!/usr/bin/env python3
"""
Database Centroids Checker
==========================
Check if centroids have been properly stored in the database after analytics success.
"""

import psycopg2
import psycopg2.extras
import os
import json
from datetime import datetime
from typing import Dict, List, Any

def connect_to_database():
    """Connect to the vector database."""
    try:
        connection = psycopg2.connect(
            host=os.getenv("POSTGRES_VECTOR_HOST", "postgres-vector"),
            port=5432,
            database="vector_db",
            user="postgres",
            connect_timeout=5
        )
        return connection
    except Exception as e:
        print(f"❌ Failed to connect to database: {e}")
        return None

def get_centroids_statistics(conn):
    """Get comprehensive statistics about centroids."""
    print("\n🔍 CENTROIDS STATISTICS")
    print("=" * 50)
    
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
            # Overall statistics
            cursor.execute("""
                SELECT 
                    COUNT(*) as total_centroids,
                    COUNT(DISTINCT parent_id) as unique_parents,
                    COUNT(DISTINCT parent_type) as parent_types,
                    AVG(n_points) as avg_points_per_centroid,
                    SUM(n_points) as total_points,
                    AVG(inertia) as avg_inertia,
                    MIN(created_at) as earliest_created,
                    MAX(updated_at) as latest_updated
                FROM centroids
            """)
            
            stats = cursor.fetchone()
            if stats:
                print(f"📊 Total Centroids: {stats['total_centroids']}")
                print(f"📊 Unique Parents: {stats['unique_parents']}")
                print(f"📊 Parent Types: {stats['parent_types']}")
                print(f"📊 Total Points: {stats['total_points']}")
                print(f"📊 Avg Points per Centroid: {stats['avg_points_per_centroid']:.2f}" if stats['avg_points_per_centroid'] else "N/A")
                print(f"📊 Avg Inertia: {stats['avg_inertia']:.4f}" if stats['avg_inertia'] else "N/A")
                print(f"📊 Earliest Created: {stats['earliest_created']}")
                print(f"📊 Latest Updated: {stats['latest_updated']}")
                
                # Breakdown by parent type
                print("\n📋 BREAKDOWN BY PARENT TYPE")
                print("-" * 30)
                cursor.execute("""
                    SELECT 
                        parent_type,
                        COUNT(*) as centroids_count,
                        COUNT(DISTINCT parent_id) as unique_parents,
                        AVG(n_points) as avg_points,
                        SUM(n_points) as total_points
                    FROM centroids
                    GROUP BY parent_type
                    ORDER BY parent_type
                """)
                
                breakdowns = cursor.fetchall()
                for breakdown in breakdowns:
                    print(f"  {breakdown['parent_type'].upper()}:")
                    print(f"    - Centroids: {breakdown['centroids_count']}")
                    print(f"    - Unique Parents: {breakdown['unique_parents']}")
                    print(f"    - Total Points: {breakdown['total_points']}")
                    print(f"    - Avg Points: {breakdown['avg_points']:.2f}" if breakdown['avg_points'] else "N/A")
                    
    except Exception as e:
        print(f"❌ Error getting centroids statistics: {e}")

def get_recent_centroids(conn, limit=5):
    """Get the most recently created centroids."""
    print(f"\n🕐 RECENT CENTROIDS (Last {limit})")
    print("=" * 50)
    
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
            cursor.execute("""
                SELECT 
                    id,
                    parent_id,
                    parent_type,
                    parent_label,
                    cluster_id,
                    n_points,
                    inertia,
                    created_at,
                    updated_at
                FROM centroids
                ORDER BY created_at DESC
                LIMIT %s
            """, (limit,))
            
            centroids = cursor.fetchall()
            
            if centroids:
                for i, centroid in enumerate(centroids, 1):
                    print(f"\n🎯 Centroid {i}:")
                    print(f"   ID: {centroid['id']}")
                    print(f"   Parent: {centroid['parent_type']}/{centroid['parent_label']}")
                    print(f"   Cluster ID: {centroid['cluster_id']}")
                    print(f"   Points: {centroid['n_points']}")
                    print(f"   Inertia: {centroid['inertia']:.4f}")
                    print(f"   Created: {centroid['created_at']}")
                    print(f"   Updated: {centroid['updated_at']}")
            else:
                print("❌ No centroids found")
                
    except Exception as e:
        print(f"❌ Error getting recent centroids: {e}")

def get_parents_with_centroids(conn):
    """Get all parents (topics/schemas) that have centroids."""
    print("\n🎯 PARENTS WITH CENTROIDS")
    print("=" * 50)
    
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
            cursor.execute("""
                SELECT 
                    parent_type,
                    parent_id,
                    parent_label,
                    COUNT(*) as centroids_count,
                    AVG(n_points) as avg_points,
                    SUM(n_points) as total_points,
                    MIN(created_at) as first_centroid_created,
                    MAX(updated_at) as last_centroid_updated
                FROM centroids
                GROUP BY parent_type, parent_id, parent_label
                ORDER BY parent_type, parent_label
            """)
            
            parents = cursor.fetchall()
            
            if parents:
                for parent in parents:
                    print(f"\n📝 {parent['parent_type'].upper()}: {parent['parent_label']}")
                    print(f"   Parent ID: {parent['parent_id']}")
                    print(f"   Centroids: {parent['centroids_count']}")
                    print(f"   Total Points: {parent['total_points']}")
                    print(f"   Avg Points: {parent['avg_points']:.2f}" if parent['avg_points'] else "N/A")
                    print(f"   First Created: {parent['first_centroid_created']}")
                    print(f"   Last Updated: {parent['last_centroid_updated']}")
            else:
                print("❌ No parents with centroids found")
                
    except Exception as e:
        print(f"❌ Error getting parents with centroids: {e}")

def compare_with_available_data(conn):
    """Compare centroids with available topics and schemas."""
    print("\n🔍 COMPARISON WITH AVAILABLE DATA")
    print("=" * 50)
    
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
            # Get topics statistics
            cursor.execute("""
                SELECT 
                    COUNT(*) as total_topics,
                    COUNT(CASE WHEN topic_vector IS NOT NULL THEN 1 END) as topics_with_vectors,
                    AVG(n_points) as avg_points_per_topic
                FROM topics
            """)
            
            topics_stats = cursor.fetchone()
            
            # Get schemas statistics
            cursor.execute("""
                SELECT 
                    COUNT(*) as total_schemas,
                    COUNT(CASE WHEN schema_vector IS NOT NULL THEN 1 END) as schemas_with_vectors,
                    AVG(n_points) as avg_points_per_schema
                FROM schemas
            """)
            
            schemas_stats = cursor.fetchone()
            
            # Get subnodes statistics
            cursor.execute("""
                SELECT 
                    COUNT(*) as total_subnodes,
                    COUNT(CASE WHEN subnode_vector IS NOT NULL THEN 1 END) as subnodes_with_vectors
                FROM subnodes
            """)
            
            subnodes_stats = cursor.fetchone()
            
            # Get centroids by parent type
            cursor.execute("""
                SELECT 
                    parent_type,
                    COUNT(DISTINCT parent_id) as parents_with_centroids,
                    COUNT(*) as total_centroids
                FROM centroids
                GROUP BY parent_type
            """)
            
            centroids_by_type = {row['parent_type']: row for row in cursor.fetchall()}
            
            print("📊 TOPICS:")
            print(f"   Total Topics: {topics_stats['total_topics']}")
            print(f"   Topics with Vectors: {topics_stats['topics_with_vectors']}")
            print(f"   Topics with Centroids: {centroids_by_type.get('topic', {}).get('parents_with_centroids', 0)}")
            print(f"   Total Topic Centroids: {centroids_by_type.get('topic', {}).get('total_centroids', 0)}")
            print(f"   Avg Points per Topic: {topics_stats['avg_points_per_topic']:.2f}" if topics_stats['avg_points_per_topic'] else "N/A")
            
            print("\n📊 SCHEMAS:")
            print(f"   Total Schemas: {schemas_stats['total_schemas']}")
            print(f"   Schemas with Vectors: {schemas_stats['schemas_with_vectors']}")
            print(f"   Schemas with Centroids: {centroids_by_type.get('schema', {}).get('parents_with_centroids', 0)}")
            print(f"   Total Schema Centroids: {centroids_by_type.get('schema', {}).get('total_centroids', 0)}")
            print(f"   Avg Points per Schema: {schemas_stats['avg_points_per_schema']:.2f}" if schemas_stats['avg_points_per_schema'] else "N/A")
            
            print("\n📊 SUBNODES:")
            print(f"   Total Subnodes: {subnodes_stats['total_subnodes']}")
            print(f"   Subnodes with Vectors: {subnodes_stats['subnodes_with_vectors']}")
            
            # Analysis
            print("\n🔍 ANALYSIS:")
            topic_coverage = centroids_by_type.get('topic', {}).get('parents_with_centroids', 0) / max(topics_stats['topics_with_vectors'], 1) * 100
            schema_coverage = centroids_by_type.get('schema', {}).get('parents_with_centroids', 0) / max(schemas_stats['schemas_with_vectors'], 1) * 100
            
            print(f"   Topic Centroids Coverage: {topic_coverage:.1f}%")
            print(f"   Schema Centroids Coverage: {schema_coverage:.1f}%")
            
    except Exception as e:
        print(f"❌ Error comparing with available data: {e}")

def check_recent_activity(conn):
    """Check for recent analytics activity."""
    print("\n⏰ RECENT ANALYTICS ACTIVITY")
    print("=" * 50)
    
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
            # Check for centroids created in the last hour
            cursor.execute("""
                SELECT 
                    COUNT(*) as recent_centroids,
                    MAX(created_at) as latest_created
                FROM centroids
                WHERE created_at > NOW() - INTERVAL '1 hour'
            """)
            
            recent = cursor.fetchone()
            
            if recent['recent_centroids'] > 0:
                print(f"✅ Recent Activity Found!")
                print(f"   Centroids created in last hour: {recent['recent_centroids']}")
                print(f"   Latest created: {recent['latest_created']}")
                
                # Get details of recent centroids
                cursor.execute("""
                    SELECT 
                        parent_type,
                        parent_label,
                        cluster_id,
                        n_points,
                        created_at
                    FROM centroids
                    WHERE created_at > NOW() - INTERVAL '1 hour'
                    ORDER BY created_at DESC
                """)
                
                recent_centroids = cursor.fetchall()
                print(f"\n📋 Recent Centroids Details:")
                for centroid in recent_centroids:
                    print(f"   - {centroid['parent_type']}/{centroid['parent_label']} cluster_{centroid['cluster_id']} ({centroid['n_points']} points) at {centroid['created_at']}")
                    
            else:
                print("⚠️ No recent centroid activity found (last hour)")
                
                # Check for any centroids created today
                cursor.execute("""
                    SELECT 
                        COUNT(*) as today_centroids,
                        MAX(created_at) as latest_today
                    FROM centroids
                    WHERE created_at > CURRENT_DATE
                """)
                
                today = cursor.fetchone()
                
                if today['today_centroids'] > 0:
                    print(f"📅 Centroids created today: {today['today_centroids']}")
                    print(f"   Latest created today: {today['latest_today']}")
                else:
                    print("❌ No centroids created today")
                    
    except Exception as e:
        print(f"❌ Error checking recent activity: {e}")

def main():
    """Main function to check centroids database."""
    print("🔍 CENTROIDS DATABASE CHECKER")
    print("=" * 60)
    print(f"🕐 Check Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    # Connect to database
    conn = connect_to_database()
    if not conn:
        return
    
    try:
        print("✅ Database connection successful")
        
        # Run all checks
        get_centroids_statistics(conn)
        get_recent_centroids(conn)
        get_parents_with_centroids(conn)
        compare_with_available_data(conn)
        check_recent_activity(conn)
        
        print("\n" + "=" * 60)
        print("✅ Database check completed!")
        
    except Exception as e:
        print(f"❌ Error during database check: {e}")
    finally:
        conn.close()

if __name__ == "__main__":
    main() 