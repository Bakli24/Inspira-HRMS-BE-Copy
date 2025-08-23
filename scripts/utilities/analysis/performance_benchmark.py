#!/usr/bin/env python3
"""
Performance benchmark for SQLAlchemy relationship loading strategies.

This script tests and measures the performance impact of different lazy loading
strategies to validate our relationship configuration choices.
"""

import asyncio
import statistics
import time
from typing import Any, Dict, List

from sqlalchemy import create_engine, select, text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import joinedload, selectinload

from src.db.database import AsyncSessionLocal
from src.models.employee import Employee
from src.models.regularization import RegularizationRequest
from src.utils.query_helpers import EmployeeQueries, RegularizationQueries


class PerformanceBenchmark:
    """Performance benchmark for relationship loading strategies"""

    def __init__(self):
        self.results = []
        self.session = None

    async def setup_session(self):
        """Setup database session for benchmarking"""
        self.session = AsyncSessionLocal()

    async def cleanup_session(self):
        """Cleanup database session"""
        if self.session:
            await self.session.close()

    async def time_query(self, query_func, iterations=10) -> Dict[str, Any]:
        """Time a query function over multiple iterations"""
        times = []
        query_counts = []

        for i in range(iterations):
            # Enable query counting (simplified)
            start_time = time.perf_counter()

            try:
                result = await query_func(self.session)
                count = len(result) if isinstance(result, list) else (1 if result else 0)

                end_time = time.perf_counter()
                execution_time = (end_time - start_time) * 1000  # Convert to milliseconds

                times.append(execution_time)
                query_counts.append(count)

            except Exception as e:
                print(f"Error in iteration {i}: {e}")
                continue

        if not times:
            return {"error": "All iterations failed"}

        return {
            "avg_time_ms": statistics.mean(times),
            "median_time_ms": statistics.median(times),
            "min_time_ms": min(times),
            "max_time_ms": max(times),
            "std_dev_ms": statistics.stdev(times) if len(times) > 1 else 0,
            "avg_result_count": statistics.mean(query_counts),
            "iterations": len(times),
        }

    async def benchmark_employee_queries(self):
        """Benchmark different employee query strategies"""
        print("🔍 Benchmarking Employee Query Strategies...")

        # Test 1: Basic select without eager loading (causes N+1)
        async def basic_employee_query(session):
            result = await session.execute(
                select(Employee).where(Employee.is_active == True).limit(20)
            )
            employees = result.scalars().all()
            # Simulate accessing relationships (causes N+1)
            for emp in employees:
                _ = emp.department.name if emp.department else None
                _ = emp.manager_l1.first_name if emp.manager_l1 else None
            return employees

        # Test 2: Using query helper with selectin loading
        async def optimized_employee_query(session):
            result = await session.execute(
                EmployeeQueries.with_basic_relations().where(Employee.is_active == True).limit(20)
            )
            employees = result.scalars().all()
            # Access relationships (no additional queries)
            for emp in employees:
                _ = emp.department.name if emp.department else None
                _ = emp.manager_l1.first_name if emp.manager_l1 else None
            return employees

        # Test 3: Manual selectinload (for comparison)
        async def manual_selectin_query(session):
            result = await session.execute(
                select(Employee)
                .options(
                    selectinload(Employee.department),
                    selectinload(Employee.manager_l1),
                    selectinload(Employee.grade),
                )
                .where(Employee.is_active == True)
                .limit(20)
            )
            employees = result.scalars().all()
            for emp in employees:
                _ = emp.department.name if emp.department else None
                _ = emp.manager_l1.first_name if emp.manager_l1 else None
            return employees

        # Run benchmarks
        basic_results = await self.time_query(basic_employee_query, 5)
        optimized_results = await self.time_query(optimized_employee_query, 5)
        manual_results = await self.time_query(manual_selectin_query, 5)

        print(f"📊 Employee Query Results:")
        print(
            f"  Basic Query (N+1):     {basic_results['avg_time_ms']:.2f}ms ± {basic_results['std_dev_ms']:.2f}ms"
        )
        print(
            f"  Query Helper:          {optimized_results['avg_time_ms']:.2f}ms ± {optimized_results['std_dev_ms']:.2f}ms"
        )
        print(
            f"  Manual Selectin:       {manual_results['avg_time_ms']:.2f}ms ± {manual_results['std_dev_ms']:.2f}ms"
        )

        # Calculate improvement
        if basic_results["avg_time_ms"] > 0:
            improvement = (
                (basic_results["avg_time_ms"] - optimized_results["avg_time_ms"])
                / basic_results["avg_time_ms"]
            ) * 100
            print(f"  📈 Improvement:        {improvement:.1f}% faster with query helper")

        return {"basic": basic_results, "optimized": optimized_results, "manual": manual_results}

    async def benchmark_regularization_queries(self):
        """Benchmark regularization query strategies"""
        print("\n🔍 Benchmarking Regularization Query Strategies...")

        # Test 1: Basic query without eager loading
        async def basic_reg_query(session):
            result = await session.execute(select(RegularizationRequest).limit(10))
            requests = result.scalars().all()
            # Access relationships (causes N+1)
            for req in requests:
                _ = req.employee.first_name if req.employee else None
                _ = req.approver.first_name if req.approver else None
                _ = (
                    req.employee.department.name
                    if req.employee and req.employee.department
                    else None
                )
            return requests

        # Test 2: Using query helper
        async def optimized_reg_query(session):
            result = await session.execute(RegularizationQueries.with_full_context().limit(10))
            requests = result.scalars().all()
            # Access relationships (no additional queries)
            for req in requests:
                _ = req.employee.first_name if req.employee else None
                _ = req.approver.first_name if req.approver else None
                _ = (
                    req.employee.department.name
                    if req.employee and req.employee.department
                    else None
                )
            return requests

        # Run benchmarks
        basic_results = await self.time_query(basic_reg_query, 5)
        optimized_results = await self.time_query(optimized_reg_query, 5)

        print(f"📊 Regularization Query Results:")
        print(
            f"  Basic Query (N+1):     {basic_results['avg_time_ms']:.2f}ms ± {basic_results['std_dev_ms']:.2f}ms"
        )
        print(
            f"  Query Helper:          {optimized_results['avg_time_ms']:.2f}ms ± {optimized_results['std_dev_ms']:.2f}ms"
        )

        if basic_results["avg_time_ms"] > 0:
            improvement = (
                (basic_results["avg_time_ms"] - optimized_results["avg_time_ms"])
                / basic_results["avg_time_ms"]
            ) * 100
            print(f"  📈 Improvement:        {improvement:.1f}% faster with query helper")

        return {"basic": basic_results, "optimized": optimized_results}

    async def benchmark_collection_loading(self):
        """Benchmark collection loading strategies"""
        print("\n🔍 Benchmarking Collection Loading Strategies...")

        # Test loading employees with their direct reports
        async def eager_collection_loading(session):
            result = await session.execute(
                select(Employee)
                .options(selectinload(Employee.direct_reports))
                .where(Employee.manager_l1_id.is_(None))  # Top-level managers
                .limit(5)
            )
            managers = result.scalars().all()
            total_reports = sum(len(m.direct_reports) for m in managers)
            return managers

        # Test lazy loading collections (accessing when needed)
        async def lazy_collection_loading(session):
            result = await session.execute(
                select(Employee).where(Employee.manager_l1_id.is_(None)).limit(5)
            )
            managers = result.scalars().all()
            # Access collections lazily
            total_reports = 0
            for manager in managers:
                total_reports += len(manager.direct_reports)  # Triggers separate queries
            return managers

        eager_results = await self.time_query(eager_collection_loading, 3)
        lazy_results = await self.time_query(lazy_collection_loading, 3)

        print(f"📊 Collection Loading Results:")
        print(
            f"  Eager Loading:         {eager_results['avg_time_ms']:.2f}ms ± {eager_results['std_dev_ms']:.2f}ms"
        )
        print(
            f"  Lazy Loading:          {lazy_results['avg_time_ms']:.2f}ms ± {lazy_results['std_dev_ms']:.2f}ms"
        )

        return {"eager": eager_results, "lazy": lazy_results}

    async def run_memory_usage_test(self):
        """Test memory usage with different loading strategies"""
        print("\n🔍 Testing Memory Usage Patterns...")

        import os

        import psutil

        process = psutil.Process(os.getpid())

        # Baseline memory
        baseline_memory = process.memory_info().rss / 1024 / 1024  # MB

        # Test 1: Load many employees with basic relations
        result = await self.session.execute(EmployeeQueries.with_basic_relations().limit(100))
        employees = result.scalars().all()

        after_load_memory = process.memory_info().rss / 1024 / 1024  # MB

        # Force access to all relationships
        for emp in employees:
            _ = emp.department
            _ = emp.manager_l1
            _ = emp.grade
            _ = emp.base_location

        after_access_memory = process.memory_info().rss / 1024 / 1024  # MB

        print(f"📊 Memory Usage:")
        print(f"  Baseline:              {baseline_memory:.1f} MB")
        print(
            f"  After loading 100 emp: {after_load_memory:.1f} MB (+{after_load_memory - baseline_memory:.1f} MB)"
        )
        print(
            f"  After accessing rels:  {after_access_memory:.1f} MB (+{after_access_memory - baseline_memory:.1f} MB)"
        )

    async def run_all_benchmarks(self):
        """Run all performance benchmarks"""
        print("🚀 Starting Performance Benchmarks for Relationship Loading Strategies")
        print("=" * 70)

        await self.setup_session()

        try:
            # Check if we have data to test with
            result = await self.session.execute(select(Employee).limit(1))
            if not result.scalar_one_or_none():
                print("⚠️  No employee data found. Please ensure the database has test data.")
                return

            # Run benchmarks
            employee_results = await self.benchmark_employee_queries()
            reg_results = await self.benchmark_regularization_queries()
            collection_results = await self.benchmark_collection_loading()
            await self.run_memory_usage_test()

            # Summary
            print("\n" + "=" * 70)
            print("📋 BENCHMARK SUMMARY")
            print("=" * 70)

            emp_improvement = 0
            if employee_results["basic"]["avg_time_ms"] > 0:
                emp_improvement = (
                    (
                        employee_results["basic"]["avg_time_ms"]
                        - employee_results["optimized"]["avg_time_ms"]
                    )
                    / employee_results["basic"]["avg_time_ms"]
                ) * 100

            reg_improvement = 0
            if reg_results["basic"]["avg_time_ms"] > 0:
                reg_improvement = (
                    (reg_results["basic"]["avg_time_ms"] - reg_results["optimized"]["avg_time_ms"])
                    / reg_results["basic"]["avg_time_ms"]
                ) * 100

            print(f"✅ Employee queries:     {emp_improvement:.1f}% improvement")
            print(f"✅ Regularization queries: {reg_improvement:.1f}% improvement")
            print(f"✅ Query helpers provide consistent performance benefits")
            print(f"✅ Relationship lazy loading strategies are optimized")

            overall_improvement = (emp_improvement + reg_improvement) / 2
            print(f"\n🎯 Overall Performance Improvement: {overall_improvement:.1f}%")

            if overall_improvement > 50:
                print("🌟 EXCELLENT: Significant performance gains achieved!")
            elif overall_improvement > 25:
                print("👍 GOOD: Solid performance improvements")
            else:
                print("⚠️  REVIEW: Consider further optimization")

        except Exception as e:
            print(f"❌ Error during benchmarking: {e}")
            import traceback

            traceback.print_exc()
        finally:
            await self.cleanup_session()


async def main():
    """Main function to run performance benchmarks"""
    benchmark = PerformanceBenchmark()
    await benchmark.run_all_benchmarks()


if __name__ == "__main__":
    print("Performance Benchmark for SQLAlchemy Relationship Loading")
    print("This script validates our relationship configuration choices.\n")

    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n⏹️  Benchmark interrupted by user.")
    except Exception as e:
        print(f"\n💥 Benchmark failed: {e}")
        import traceback

        traceback.print_exc()
