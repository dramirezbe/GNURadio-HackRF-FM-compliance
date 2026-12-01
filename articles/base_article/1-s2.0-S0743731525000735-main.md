---
source: /home/javastral-gcpds/Downloads/1-s2.0-S0743731525000735-main.pdf
sami_version: 0.4.5
---
![](1-s2.0-S0743731525000735-main_assets/_page_0_Picture_1.jpeg)

![](1-s2.0-S0743731525000735-main_assets/_page_0_Picture_4.jpeg)

![](1-s2.0-S0743731525000735-main_assets/_page_0_Picture_7.jpeg)

# Optimal scheduling algorithms for software-defined radio pipelined and replicated task chains on multicore architectures

Diane Orhan <sup>a</sup>*[,](http://orcid.org/0009-0003-1934-7194) ,*∗, Laércio Lima Pilla <sup>a</sup>*[,](http://orcid.org/0000-0003-0997-586X)* , Denis Barthou <sup>b</sup>, Adrien Cassagne <sup>c</sup>, Olivier Aumage <sup>a</sup>, Romain Tajan <sup>d</sup>, Christophe Jégo <sup>d</sup>, Camille Leroux <sup>d</sup>

#### A R T I C L E I N F O A B S T R A C T

#### *Keywords:*

Pipelined workflow scheduling

Replication

Software-defined radio

Optimal algorithm

Linear task chains

Streaming

Software-Defined Radio (SDR) represents a move from dedicated hardware to software implementations of digital communication standards. This approach offers flexibility, shorter time to market, maintainability, and lower costs, but it requires an optimized distribution tasks in order to meet performance requirements. Thus, we study the problem of scheduling SDR linear task chains of stateless and stateful tasks for streaming processing. We model this problem as a pipelined workflow scheduling problem based on pipelined and replicated parallelism on homogeneous resources. We propose an optimal dynamic programming solution and an optimal greedy algorithm named OTAC for maximizing throughput while also minimizing resource utilization. Moreover, the optimality of the proposed scheduling algorithm is proved. We evaluate our solutions and compare their execution times and schedules to other algorithms using synthetic task chains and an implementation of the DVB-S2 communication standard on the AFF3CT SDR Domain Specific Language. Our results demonstrate how OTAC quickly finds optimal schedules, leading consistently to better results than other algorithms, or equivalent results with fewer resources.

### **1. Introduction**

Digital communication standards have traditionally been implemented on dedicated hardware in order to meet real-time constraints. These implementations achieve high performance and low energy consumption at the expense of flexibility and high development costs [\[1](#page-11-0)]. Such issues have been increasing in importance as communications standards, such as the 5G mobile standard, evolved to handle usage profiles in a versatile manner [\[2](#page-11-0)], fueling a transition from hardware to software implementations.

Software deployments offer flexibility, maintainability, shorter time to market, and lower costs (e.g., shared hardware). This approach is expressed in **Software-Defined Radio (SDR)**, where components of a digital communication chain responsible for the physical layer (layer 1 in the OSI model) and the media access control sublayer (layer 2) are implemented in software and run on standard processors or reconfigurable hardware [\[3--6](#page-11-0)]. SDR is a growing field with applications in research, industry, and military with a market value of 25B USD in 2022 [\[7](#page-11-0)]. One of its main challenges lies in the distribution of its computations over the available hardware (e.g., multicore architecture), in line with required performance.

The computations of digital communications are implemented as a series of *tasks* connected in a directed graph (linear *chains*, in our context). These tasks can be grouped and partitioned in a sequence of stages in a **pipeline** with each stage using its own core to improve throughput. Nonetheless, pipelining alone may not be sufficient to maximally use the available hardware parallelism. This limitation can be overcome by **replicating** some pipeline stages on different cores and distributing frames in a round-robin fashion among replicas [\[8](#page-11-0)]. Still, replication is limited to stages composed of *stateless*<sup>1</sup> tasks only, to ensure consistency with the original sequential task execution.

**The combination of pipelining and replication provides a framework to achieve high throughput** [\[3\]](#page-11-0), and it can also provide economic and (indirect) environmental benefits. For instance, by making the best use of the available multicore hardware on antennas, one may avoid or delay the expenses and emissionsrelated to acquiring new hard-

<sup>a</sup> *Univ. Bordeaux, CNRS, Bordeaux INP, INRIA, LaBRI, UMR 5800, 200 avenue de la Vieille Tour, Talence, 33405, France*

<sup>b</sup> *Bordeaux INP, University of Bordeaux, Talence, 33405, France*

<sup>c</sup> *LIP6, Sorbonne Université, CNRS, UMR 7606, 4 place Jussieu, Paris, 75252, France*

<sup>d</sup> *Univ. Bordeaux, CNRS, Bordeaux INP, IMS, UMR 5218, 351 Cours de la Libération, Talence, 33405, France*

<sup>\*</sup> Corresponding author.

*E-mail address:* [diane.orhan@inria.fr](mailto:diane.orhan@inria.fr) (D. Orhan).

<sup>1</sup> *Stateless* tasks depend only on their current input (e.g., a filter), while *stateful* tasks are also influenced by their internal state (due to previous inputs).

<span id="page-1-0"></span>ware to handle new digital communication standards. However, **finding the best schedule is challenging**. Automatic approaches have so far been limited to: Applying only pipelining [\[9,10\]](#page-11-0) or replication [\[11\]](#page-11-0); Using Integer Linear Programming [\[12,8,13](#page-11-0)], with potential prohibitive computation time; Using heuristics [\[12,14\]](#page-11-0) and trading optimality for a faster computation time; Or avoiding these decisions altogether by assigning a single task per thread and leaving the scheduling work to the operating system [\[15](#page-11-0)].

**We propose a fast, optimal algorithm, named OTAC, for scheduling pipelined and replicated task chains on homogeneous computing resources** for SDR. The schedule first maximizes throughput and then minimizes the number of required cores, based on the characteristics of the communication chain and a given maximum number of cores. Although we focus on SDR, we believe these ideas can be useful for other applications, such as large AI models [\[16](#page-11-0)] and high-throughput stream processing for Astronomy [\[17,18\]](#page-11-0). Our main contributions are the following:

*⋆* We provide a formulation of this throughput optimization problem, and we propose a (slow) dynamic programming solution to it (Section [3](#page-2-0)). *⋆* We propose a new greedy algorithm named OTAC, and we prove its optimality (Section [4\)](#page-3-0). *⋆* We evaluate their execution time and their schedules using synthetic task chains and an implementation of the Digital Video Broadcasting -- Second Generation (DVB-S2) standard [\[19](#page-11-0)] (Section [5](#page-5-0)).

The remaining sections are organized as follows: Section 2 describes related work, and Section [6](#page-9-0) provides concluding remarks.

# **2. Context and related work**

We organize this discussion in four parts: an example that illustrates the problem, pipelined workflow scheduling problems, scheduling solutions for other related applications, and design solutions for SDR.

# *2.1. Communication chain and scheduling example*

Consider the simple case of the SDR digital communication standard (chain) in Fig. [1a](#page-2-0) composed of *𝑁* =5 tasks with computations weights (latencies) *𝑤*<sup>1</sup> =1, *𝑤*<sup>2</sup> =3, *𝑤*<sup>3</sup> =4, *𝑤*<sup>4</sup> = *𝑤*<sup>5</sup> =2 (this notation is explained in Section [3](#page-2-0)). Data is processed by every single task in the given order of the chain. The whole sequential processing of data by the chain has a latency of 12 units of time (UT). Our focus is the throughput of the chain, meaning how much data is processed by unit of time. If only one resource is allocated to the chain, the throughput will be <sup>1</sup> <sup>12</sup> *𝑈𝑇* −1. The first, second and fifth tasks are stateful and cannot be replicated, while the third and the fourth tasks are stateless and replicable. We want to find optimal schedules, using interval mapping, when only 3 or 6 resources are available.

An optimal schedule for 3 resources is found by putting the first two tasks together in one stage, the third one by itself, and the last two ones in another stage. We will note this as (𝗇*,*𝗋) = ((2*,* 1*,* 2)*,*(1*,* 1*,* 1)) (see Section [3](#page-2-0)). This solution is illustrated in Fig. [1](#page-2-0)b. In this case, the maximal stage latency is the latency of the second stage 4 *𝑈𝑇* with the second stage, leading to the throughput *𝑇* = <sup>1</sup> <sup>4</sup> *𝑈𝑇* −1. Any other partition (or using fewer resources) would lead to a lower throughput, so this solution is optimal.

An optimal schedule using 6 resources is illustrated in Fig. [1c](#page-2-0). The optimal solution is made by putting the first and the second tasks alone in their stages, the second and fourth in the same stage using two resources (i.e., replication), and the fifth task alone in its stage, i.e. (𝗇*,*𝗋) = ((1*,* 1*,* 2*,* 1)*,*(1*,* 1*,* 2*,* 1)). It leads to a throughput *𝑇* = <sup>1</sup> <sup>3</sup> *𝑈𝑇* −1. Notice that the second and the third stages have the same maximal weight in this solution. Using an additional resource in the third stage would reduce its weight. However, this would not improve the throughput of the chain, so the optimal solution uses only 5 resources. These optimal solutions can be found by our proposed algorithm named OTAC, as will be shown in Section [4](#page-3-0).

#### *2.2. Pipelined workflow scheduling problems*

Our scheduling problem is related to **pipelined workflow scheduling** problems focused on throughput optimization. A survey by Benoit et al. [\[20](#page-11-0)] distinguishes four kinds of parallelism in these problems: (i) *Task parallelism*, two or more independent tasks execute simultaneously on the same data; (ii) *Pipelined parallelism*, two dependent tasks execute on different data; (iii) *Data parallelism*, multiple resources execute the same task on parts of the same data; (iv) *Replicated parallelism*, several copies of a single task operate on different data. In our SDR context, only pipelined and replicated parallelism is considered. Task parallelism rarely exists in digital communication systems since it adds synchronization overhead at a task granularity, and tasks have low latency (around tens of microseconds). Data parallelism would also require extra synchronization. In our context, pipeline and replicated parallelism are the best choice as they enable throughput improvements.

When *only pipelining is possible (all tasks are stateful)*, the problem becomes a classical chains-to-chains partitioning (CCP) problem with known optimal solutions [\[21,9,22,10](#page-11-0)]. For instance, Nicol's algorithm [\[22,10\]](#page-11-0) optimally minimizes the period by means of a dichotomic search on the possible maximal stage durations and of a greedy approach to partition the tasks among the pipeline stages. Agrawal, Benoit and Robert [\[23\]](#page-11-0) propose a dynamic programming solution for this problem while also taking into consideration the communication time between tasks. We provide another dynamic programming solution to our problem, including pipelining and replication, in Section [3.1.](#page-3-0) Meanwhile, *when replication is possible and all tasks are stateless*, an optimal solution is a single partition with all tasks, replicated among all available resources [\[11](#page-11-0)]. However, *no optimal solution has been proposed so far using pipelining and replication when both stateless and stateful tasks are present.*

# *2.3. Scheduling on related applications*

In the related context of latency minimization, it is known that pipelining and replication have no positive effect on latency for task chains [\[11,20\]](#page-11-0). For more generic directed acyclic graphs (DAGs), the problem is known to be NP-Complete [\[24\]](#page-11-0), and heuristics proposed for related objectives and DAGs are usually not applicable directly in our context. For instance, Vydyanathan et al. [\[25\]](#page-11-0) propose a heuristic for optimizing both latency and resources assigned under throughput constraints using pipelining and replication for application workflows. Nonetheless, the solution assumes that all tasks can be replicated, which is not possible for stateful tasks.

De Matteis et al. [\[26\]](#page-11-0) provide a heuristic that analyzes and partitions a task graph in order to minimize its latency for streaming task graph. The partition is made accordingly of the data volume between tasks, aiming for balance. This method considers both pipeline parallelism and temporal multiplexing, but no replication.

Pipelining is also present in optimizing training of large AI models. DAPPLE [\[16\]](#page-11-0) proposes a scheduling scheme with both pipeline and data parallelism for training DNN models. It is based on partitioning stages and mapping resources, and can be seen as a pipeline planning problem. Although DAPPLE similarly focuses on throughput, it does not consider resource minimization. Additionally, it considers the memory limitations of devices, which is not considered currently on our problem but could be considered in the future.

# *2.4. Design solutions employed on SDR*

There are multiple frameworks and tools dedicated to the design and implementation of SDR or signal processing systems. Each framework

<span id="page-2-0"></span>(a) Chain composed of 5 tasks. Each box represents a task. The number of inside represents the weight (latency). Boxes with solid lines represent stateful tasks, while dashed lines represent stateless tasks.

(c) Optimal schedule for 6 resources. Tasks in the third stage  $s_3$  are duplicated to represent 2 resources allocated to this stage. Only 5 resources are necessary for the optimal solution.

**Fig. 1.** Example of a task chain and its optimal schedule for 3 and 6 resources.

implements and schedules tasks in its own way, which has led to different optimization solutions.

**GNU Radio** [\[27\]](#page-11-0) is the most widely used open source framework in this domain. It provides an extensible library of signal processing *blocks* (tasks) to be combined in a flowgraph. In its current implementation (version 3*.*0), GNU Radio employs Thread Per Block scheduling [\[15\]](#page-11-0). Thus, each task is assigned to its own thread, and thread management is left to the operating system or to another runtime such as CEDR [\[28\]](#page-11-0). Although simpler, this approach can lead to performance problems related to locality, to thread priorities and scheduling policies [\[15](#page-11-0)], or even related to the overhead of managing too many threads per core [\[29\]](#page-11-0). For these reasons, future plans for GNU Radio 4*.*0 include the removal of this constraint, allowing more than one block per thread and better scheduling policies [\[29](#page-11-0)]. In this sense, we believe GNU Radio can benefit from OTAC in the future.

**StreamIt** is a Domain Specific Language (DSL) that provides an environment for developing SDR chains [\[30](#page-11-0)]. Unlike GNU Radio, StreamIt has its own scheduling algorithm built into its compiler [\[31\]](#page-11-0). It is based on a greedy algorithm that applies pipelined parallelism (*vertical fusion*) when fewer cores than tasks are available, or replicated parallelism (*horizontal fission*) when cores are abundant [\[31\]](#page-11-0). Meanwhile, OTAC uses both kinds of parallelism to maximize throughput while minimizing resource utilization.

Kudlur and Mahlke [\[8\]](#page-11-0) use Integer Linear Programming (ILP) to model the problem of scheduling StreamIt stream graphs. As ILP is NP-Hard and the model makes individual decisions for each task, this approach is not considered scalable [\[14](#page-11-0)]. Yi et al. [\[13](#page-11-0)] proposed grouping non-contiguous tasks together into batches that are then scheduled using ILP. This approach trades optimality for faster decisions. Che, Panda, and Chatha [\[12](#page-11-0)] apply a similar ILP formulation but also propose a heuristic that fuses stateful batches to free resources for replicating the slowest batches. Gayen et al. [\[14\]](#page-11-0) avoid batching tasks by relaxing the ILP formulation into a Mixed Integer Linear Programming format and combining it with a rounding heuristic in order to accelerate decisions. These approaches have the drawback of trying to assign all available resources, which can lead to performance losses due to overhead [\[14](#page-11-0)]. Additionally, by bunching together non-contiguous tasks, communication overhead is increased by having to transfer data extraneous times between cores. In contrast, OTAC provides optimal schedules and fast decisions for digital communication chains, while also avoiding additional communication overhead.

**Array-OL** is a DSL for processing multidimensional streams for video streaming [\[32\]](#page-11-0). Similarly to StreamIt [\[31](#page-11-0)], it leaves the scheduling optimization process to its compiler. Nonetheless, one of its main contributions comes from exploring the data parallelism in the multidimensional streams. This kind of parallelism is not considered in this work.

Finally, **AFF3CT** [\[3\]](#page-11-0) is a DSL, whose multi-threaded runtime **StreamPU** [\[33\]](#page-11-0) provides pipelined and replicated parallelism for SDR. When a contiguous sequence of tasks is assigned to the same pipeline stage, StreamPU's precompiler is able to fuse these tasks to avoid unnecessary data transfers and synchronization. The designer is responsible for deciding which tasks belong in each pipeline stage and which stages are replicated [\[34\]](#page-11-0). We overcome this issue by proposing an automatic and optimal schedule.

# **3. Problem definition**

The optimization of SDR communication chains' throughput can be depicted as a pipelined workflow scheduling problem with special constraints. These problems can be characterized by their workflow model, system model, performance model, and mapping strategy [\[20](#page-11-0)].

The workflow can be described as a linear chain of *𝑁* sequential tasks ={*𝜏*1*,*…*,𝜏𝑁* }, meaning *𝜏𝑖* can only execute after *𝜏𝑖*−1. This is constrained by the nature of streaming application in which data must be computed by each task, entirely, in a sequential manner from their point of view. A task *𝜏𝑖* has a computation weight *𝑤𝑖* (i.e., its latency). Communication weights are not explicitly considered because we focus on multicore architectures2 and interval mapping, which enforces that all (and only) tasks in an interval of task indexes share the same resource [\[20](#page-11-0)], leading to a situation that minimizes data transfers. Regarding their execution, tasks are partitioned into two subsets *<sup>𝐹</sup>* and *<sup>𝐿</sup>* for *stateful* and *stateless* tasks. Stateful tasks maintain an internal state that is set by previously seen data, so they cannot be replicated without changing the results of the task chain. For instance, most synchronization tasks are stateful as they have a strong data dependency at the symbol level. Stateless tasks, meanwhile, carry no internal state and can be replicated without side effects. Such is the case of decoder tasks.

Our system is composed of *𝑅* fully-connected homogeneous resources (e.g., cores). The mapping strategy on our system is known as interval mapping, where is partitioned into *𝑘* contiguous intervals. We call the *𝑖 𝑡ℎ* interval in the format [*𝜏𝑏,𝜏𝑒*] (*<sup>𝑏</sup>* <sup>≤</sup> *<sup>𝑒</sup>*) a *stage* noted as *𝑠𝑖*. A stage is defined as stateless if it contains only stateless tasks, otherwise it is stateful. We define *𝑟𝑖* as the number of resources dedicated to *𝑠𝑖* verifying ∑*<sup>𝑘</sup> <sup>𝑖</sup>*=1 *𝑟𝑖* <sup>≤</sup> *𝑅*. The weight of stage *𝑠𝑖* is defined based on the nature of its tasks and on *𝑟𝑖* (Eq. [\(1](#page-3-0))).

Our primary objective is to *maximize throughput* (*𝑇* ). As throughput is inversely proportional to the period (i.e., *𝑇* = *<sup>𝐵</sup> <sup>𝑃</sup>* , where *<sup>𝑃</sup>* represents the period and *𝐵* represents the amount of data processed per frame), we will refer to this problem as a **period minimization** problem [\[20\]](#page-11-0) in the remaining sections. The period *𝑃* of a solution (𝗌*,*𝗋) with 𝗌 =(*𝑠*1*,*…*,𝑠𝑘*) and 𝗋 =(*𝑟*1*,*…*,𝑟𝑘*) is given by the greatest weight among all stages (Eq. ([2](#page-3-0))). Additionally, our secondary objective is to minimize the number of resources assigned to the solution *𝑅*′ .

<sup>2</sup> On our experimental platform, we estimate that data transfers should take under 10 μs for 200 kB (as in DVB-S2 - Section [5\)](#page-5-0) through caches using lmbench [\[35](#page-11-0)].

<span id="page-3-0"></span>
$$w(s_i, r_i) = \begin{cases} \sum_{\tau \in s_i} w_\tau & \text{if } s_i \cap \mathcal{T}_F \neq \emptyset, \ r_i \geq 1, \\ \frac{1}{r_i} \sum_{\tau \in s_i} w_\tau & \text{if } s_i \cap \mathcal{T}_F = \emptyset, \ r_i \geq 1, \\ \infty & \text{otherwise} \end{cases} \quad (1)$$

| $ \infty$                                    | otherwise |     |
|----------------------------------------------|-----------|-----|
| $P(s, r) = \max_{i=1, \dots, k} w(s_i, r_i)$ |           | (2) |

#### *3.1. Optimal solution using dynamic programming*

As our first contribution, we provide a dynamic programming-based solution for the aforementioned interval mapping problem. Let 𝖯∗(*𝑖, 𝑟*) be the best period achieved when mapping tasks from *𝜏*<sup>1</sup> to *𝜏𝑖* using up to *𝑟* resources. This can be computed using the recurrence in Eq. (3) with 𝖯∗(0*,𝑟*)=0 and 𝖯∗(*𝑖,* 0) = ∞ for *𝑖>* 0.

$$P^*(i, r) = \underset{0 \leq j < i}{\min}_{0 < q < r} \max \left( P^*(j, q), w([\tau_{j+1}, \tau_i], r - q) \right) \quad (3)$$

In this recurrence, we find a starting task *𝜏𝑗*+1 for the stage finishing at task *𝜏𝑖* or we map all tasks to the same stage. In all cases, we have to test all distributions of resources between this last stage and the previous ones. In order to find the minimum period with the fewest resources, we have to compute 𝖯∗(*𝑁,𝑅*′ ) for 1 ≤ *𝑅*′ ≤ *𝑅* and choose the solution with the minimum period with the smallest value of *𝑅*′ possible. Using dynamic programming, this recurrence can be directly computed in *𝑂*(*𝑁*2*𝑅*2) time and *𝑂*(*𝑁𝑅*) space. We provide more information about this solution in Appendix [A](#page-9-0), namely how it can be computed, a proof of its optimality, and information about how its time complexity may be reduced to *𝑂*(*𝑁𝑅*(*𝑁* + *𝑅*)) or *𝑂*(*𝑁𝑅*log*𝑁* log*𝑅*). As we believe that the dynamic programming solution may become too expensive for larger systems and task chains, we provide a faster solution in the next section. We point our readers to [\[36](#page-11-0)] for more information on dynamic programming methods.

### **4. Greedy optimal solution**

As our second contribution, we propose a novel fast optimal solution to our pipelined workflow scheduling problem. Our algorithm builds on the ideas employed for the CCP problem [\[10](#page-11-0)] while also handling statelesstasks. We present our new algorithm in Section 4.1 and its optimality proof in Section [4.2](#page-4-0). An implementation of our algorithm is freely available online [\[37](#page-11-0)].

# *4.1. Optimal maximal-packing for task chains*

OTAC (for *Optimal maximal-packing for TAsk Chains*) is based on two functions, PROBE and SOLVE. PROBE employs a greedy approach to find a solution that respects a target period *𝑃* <sup>+</sup>, while SOLVE uses a binary search to set up target periods to PROBE in order to minimize the period *𝑃* and the resources used *𝑅*′ .

**PROBE** searches a solution with a period equal to or below *𝑃* <sup>+</sup> for the linear chain of *𝑁* tasks using at most *𝑅* resources. It achieves this solution by greedily packing the most tasks together in one stage while respecting *𝑃* <sup>+</sup> and without wasting resources that could be better used in the next stage. Algorithm 1 shows how PROBE works in a loop (lines 3--25) creating stages.

While being computed, stage *𝑠𝑖* =[*𝜏𝑏,𝜏𝑒*−1] receives the most tasks possible while respecting *𝑃* <sup>+</sup> (lines 5--7). It receives one resource, unless its first task is stateless and has a weight greater than *𝑃* . If *𝑠𝑖* is stateful, nothing more is to be done to it (line 9). For stateless stages, otherwise, our novel approach is employed (lines 10--25). Using the insight that the best solution for stateless tasks is to have them all in a single partition [\[11](#page-11-0)] using enough resources to respect *𝑃* <sup>+</sup>, we try to pack the whole sequence of stateless tasks together (lines 11--12). As this new stage would require *𝑟𝑖* resources (line 13), we check if it is possible to cover more tasks with them by limiting *𝑠𝑖* to the stateless tasks that fit into *𝑟𝑖* −1 resources and leaving the remaining tasks for the next stateful stage *𝑟𝑖*+1. This is done in three steps:

# **Algorithm 1** PROBE(*𝑃* <sup>+</sup>).

```
Output: Boolean (TRUE if there is a solution, FALSE otherwise), achieved pe-
riod 𝑃𝑠𝑜𝑙 or 𝑃 +, used resources 𝑅𝑠𝑜𝑙, solution (𝗌,𝗋)
1: 𝑖 ← 0 ⊳ Current stage index
2: 𝑏 ← 0, 𝑒 ← 1 ⊳ Stage in [𝜏𝑏,𝜏𝑒[
3: while 𝑒 ≤ 𝑁 do ⊳ Loop to create packings
4: 𝑖 ← 𝑖 +1, 𝑏 ← 𝑒, 𝑒 ← 𝑏 +1
5: 𝑠𝑖 ← [𝜏𝑏,𝜏𝑏] ⊳ Adds tasks to 𝑠𝑖 while they fit
6: while 𝑒 ≤ 𝑁 and 𝑤([𝜏𝑏,𝜏𝑒], 1) ≤ 𝑃 + do
7: 𝑠𝑖 ← [𝜏𝑏,𝜏𝑒], 𝑒 ← 𝑒 +1
8: 𝑟𝑖 ← ⌈ 𝑤(𝑠𝑖,1)
𝑃 + ⌉ ⊳ Resources required for a packing
⊳ Has not fitted all tasks and 𝑠𝑖 is stateless
9: if 𝑒 ≤ 𝑁 and 𝑠𝑖 ∩ 𝐹 =∅ then
⊳ Tries to add other stateless tasks to 𝑠𝑖
10: 𝑓 ← 𝑒
11: while 𝑓 ≤ 𝑁 and 𝜏𝑓 ∈ 𝐿 do
12: 𝑠𝑖 ← [𝜏𝑏,𝜏𝑓 ], 𝑓 ← 𝑓 +1
13: 𝑟𝑖 ← ⌈ 𝑤(𝑠𝑖,1)
𝑃 + ⌉
14: if 𝑓>𝑁 then ⊳ No more successors
15: 𝑒 ← 𝑓
16: if 𝑒 ≠ 𝑓 then ⊳ 𝑠𝑖 is not the final stage, 𝜏𝑓 is stateful
17: 𝑠temp ← [𝜏𝑓 ,𝜏𝑓 ], 𝑒 ← 𝑓 ⊳ Successor stage
18: while 𝑤([𝜏𝑒−1,𝜏𝑓 ], 1) ≤ 𝑃 + do ⊳ Takes pred. tasks
19: 𝑠𝑖 ← [𝜏𝑏,𝜏𝑒−2], 𝑠temp ← [𝜏𝑒−1,𝜏𝑓 ], 𝑒 ← 𝑒 −1
20: if 𝑤(𝑠𝑖,𝑟𝑖 − 1) ≤ 𝑃 + then
21: 𝑟𝑖 ← 𝑟𝑖 −1
22: while 𝑤([𝜏𝑏,𝜏𝑒],𝑟𝑖) ≤ 𝑃 + do
23: 𝑠𝑖 ← [𝜏𝑏,𝜏𝑒], 𝑒 ← 𝑒 +1
24: else ⊳ No benefit leaving tasks to the successor
25: 𝑒 ← 𝑓, 𝑠𝑖 ← [𝜏𝑏,𝜏𝑒−1]
26: 𝑅𝑠𝑜𝑙 = ∑
𝑘=1,…,𝑖 𝑟𝑘 ⊳ Number of resources used
27: if 𝑅𝑠𝑜𝑙 ≤ 𝑅 then ⊳ Checks if the solution is valid
28: 𝑃𝑠𝑜𝑙 ← max𝑘=1,…,𝑖 𝑤(𝑠𝑘,𝑟𝑘)
29: Return (TRUE, 𝑃𝑠𝑜𝑙, 𝑅𝑠𝑜𝑙, (𝗌,𝗋))
30: else
31: Return (FALSE, 𝑃 +, 𝑅𝑠𝑜𝑙, (𝗌,𝗋))
```

#### **Algorithm 2** SOLVE(*𝑁,𝑅*).

```
Output: Minimal period 𝑃 , minimal used resources 𝑅′
1: 𝑃min ← 1
𝑅
∑
𝜏∈ 𝑤𝜏
2: 𝑃max ← 𝑃min + max𝜏∈ 𝑤𝜏
3: while 𝑃max − 𝑃min ≥ 1
𝑅 do
4: 𝑃mid ← 𝑃max +𝑃min
5: 𝑣𝑎𝑙𝑖𝑑, 𝑃𝑠𝑜𝑙, 𝑅𝑠𝑜𝑙, (𝗌,𝗋) ← PROBE(𝑃mid) ⊳ valid is TRUE if a solution was
found
6: if 𝑣𝑎𝑙𝑖𝑑 then
7: 𝑃 ← 𝑃𝑠𝑜𝑙 , 𝑅′ ← 𝑅𝑠𝑜𝑙
8: 𝑃max ← 𝑃𝑠𝑜𝑙 ⊳ 𝑃 can only get smaller
9: else
10: 𝑃min ← 𝑃𝑠𝑜𝑙 ⊳ 𝑃 can only get bigger
11: return 𝑃,𝑅′
```

- 1. We try to construct *𝑠𝑖*+1 with the successor stateful task plus tasks from *𝑠𝑖*, while respecting *𝑃* (lines 18--19).
- 2. If we are able to assign *𝑟𝑖* −1 resources to the new *𝑠𝑖* while respecting *𝑃* , then we take tasks from *𝑠𝑖*+1 back to *𝑠𝑖* that still fit in *𝑟𝑖* −1 resources (lines 20--23).
- 3. Else, *𝑠𝑖* remains with *𝑟𝑖* resources and all its original stateless tasks (lines 24--25).

After creating all stages, we check if the solution requires at most *𝑅* resources (lines 26--31). If the solution is valid, the value of *𝑃* (𝗌*,*𝗋) is returned. In total, PROBE computes a solution in *𝑂*(*𝑁*) time.

PROBE is employed by SOLVE (Algorithm 2) in order to find an optimal solution. It follows a binary search procedure similar to the one used for the CCP problem [\[10](#page-11-0)]. Its main difference comes from its stop <span id="page-4-0"></span>criterion (line 3). It must consider that the final period may be fractional due to a division of the longest stage by up to *𝑅* resources.

The binary search is done within the limits where an optimal solution can be found. At each iteration, PROBE checks if a solution exists for the middle value between these two limits. If so, then all possible solutions above this value can be discarded from the search. Otherwise, all possible solutions below it can be discarded. The search continues until the stop criterion is met, and the minimal period is returned. Using this value, we can use PROBE function to find the solution (𝗌*,*𝗋) with minimal period and number of resources.

SOLVE calls PROBE until its stop criterion is met. Given that the range of values considered is equal to *𝑤*max = max*𝜏*∈ *𝑤𝜏* , and that the loop stops when their difference is smaller than <sup>1</sup> *<sup>𝑅</sup>* , this loop is executed *𝑂*(log*𝑤*max + log*𝑅*) times. Combined with the complexity of PROBE, SOLVE computes its solution in *𝑂*(log(*𝑤*max*𝑅*)*𝑁*) time.

### *4.2. Proof of optimality*

Our new optimality proof is built upon the proofs of previous solutions for the CCP problem [\[9,22,10\]](#page-11-0). They have shown that our kind of SOLVE function always finds the minimal period, and that the optimal solution lies between our values of *𝑃𝑚𝑖𝑛* and *𝑃𝑚𝑎𝑥* [\[10](#page-11-0)].

In thissection, we prove that our greedy PROBE function always finds an optimal solution for a given target period, if one exists. We start by introducing the concepts of tight, full, and maximal packings, and prove that maximal packings cover the most tasks with the fewest resources possible. We follow by showing that PROBE always finds maximal packings. We explain that maximal packings are unique and prove that, if solutions exist, there exists a unique solution based solely on maximal packings. Thus, PROBE finds optimal solutions.

Iqbal [\[21\]](#page-11-0) has proven that our kind of greedy PROBE function always finds a solution for a given target period, if one exists. The proof is based on the idea that, by creating stateful maximal packing (defined in Section 4.2.1), the least amount of work possible is left for the next stages. We extend this idea to also work with stateless maximal packings in order to complete our optimality proof.

# *4.2.1. Packing concepts*

**Definition 1** *(Packing).* A stage (*𝑠𝑖,𝑟𝑖*) is a packing for period *𝑃* iff. its weight is smaller than or equal to *𝑃* , i.e., *𝑤*(*𝑠𝑖,𝑟𝑖*) ≤ *𝑃* .

**Definition 2** *(Tight packing).* A packing (*𝑠𝑖,𝑟𝑖*) is tight for period *𝑃* iff. no resource can be removed, i.e., *𝑤*(*𝑠𝑖,𝑟𝑖* − 1) *>𝑃* .

**Definition 3** *(Full packing).* A packing ([*𝜏𝑏,𝜏𝑒*]*,𝑟𝑖*) is full for period *𝑃* iff. it cannot include more tasks, i.e., *𝑤*([*𝜏𝑏,𝜏𝑒*+1]*,𝑟𝑖*) *>𝑃* .

**Definition 4** *(Maximal packing).* A packing (*𝑠𝑖,𝑟𝑖*) is considered maximal for period *𝑃* iff. it is full, tight, and *𝑠𝑖* is: (1) stateful; (2) stateless and has no successor; or (3) stateless and there exists a successor stateful stage *𝑠𝑖*+1 such that (*𝑠𝑖*+1*,* 1) is a maximal packing.

**Theorem 1.1.** *A maximal packing (𝑠𝑖,𝑟𝑖) with 𝑠𝑖* =[*𝜏𝑏,𝜏𝑒*] *for period 𝑃 always includes the most tasks using the fewest resources.*

**Proof.** We split the proof for stateful and stateless stages. For the former, Definition 3 means that the stage includes the most tasks possible. Meanwhile, Definition 2 and Eq. ([1\)](#page-3-0) make it that the stage needs only one resource. For the latter, Definitions 3 and 2 specify that no more tasks can be included nor resources removed. We can prove then that including more tasks and resources does not improve the solution by considering three different scenarios for the successor stage:

- 1. There is no successor stage, which is trivial.

- 2. There is a stateless stage, which is impossible by Definition 4. The optimal solution for an interval of stateless tasks is to replicate them using the available resources, not to split them into multiple stages [\[11](#page-11-0)].
- 3. There is a stateful stage *𝑠𝑖*+1 =[*𝜏𝑒*+1*,𝜏𝑓* ] such that (*𝑠𝑖*+1*,* 1) is a maximal packing. Together, these stages include *𝑓* − *𝑏* +1 tasks using *𝑟𝑖* +1 resources. If *𝑚<𝑓* − *𝑒* stateless tasks were to be moved from *𝑠𝑖*+1 to *𝑠𝑖*, then at least *𝑟𝑖* +1 resources would be necessary to pack *𝑒* + *𝑚* − *𝑏* +1 tasks (Definition 3), which are fewer tasks than before. Furthermore, if both stages were to be merged, the new stage would be stateful and not a packing anymore.

Therefore,stateless maximal packings alwaysinclude the most tasks possible using the fewest resources. □

# *4.2.2. Maximal packings in PROBE*

### **Theorem 1.2.** *PROBE always finds maximal packings.*

**Proof.** By Definition 4, maximal packings have to be tight, full, and respect one of three other conditions. Any stage (*𝑠𝑖,𝑟𝑖*) computed by PROBE has a duration *𝑤*(*𝑠𝑖,𝑟𝑖*) ≤ *𝑃* . This is ensured by the tests in lines 6, 20, and 22, and by the values of *𝑟𝑖* computed in lines 8, 13, and 21, so the stage is a packing. The value of *𝑟𝑖* cannot be reduced, so the packing is tight (Definition 2). The tests in lines 6, 11, and 22, and the attribution in line 25 ensure that no more tasks can be added to the packing, so it is full (Definition 3). Finally, the three other conditions for a maximal packing are covered as follows:

- 1. We verify if *𝑠𝑖* is stateful in line 9.
- 2. We see if *𝑠𝑖* is stateless and has no successor in line 14.
- 3. We check if *𝑠𝑖* is stateless and there exists a successor maximal packing (*𝑠𝑖*+1*,* 1) in lines 16--25. *𝑠𝑖*+1 is ensured to be stateful by the tests in lines 11 and 16 when computing *𝑠𝑖*. It is ensured to be maximal in the next iteration of the outer loop (lines 3--25) (*𝑠𝑖*+1 meets condition (1) to be maximal).

# Consequently, all packings computed by PROBE are maximal. □

# *4.2.3. Optimality of PROBE*

Given a starting task *𝜏𝑏* and a period *𝑃* , there exists a unique maximal packing with consecutive tasks ([*𝜏𝑏,𝜏𝑒*]*,𝑟𝑖*). This comes naturally from Theorem 1.1 that proves that a maximal packing always includes the most tasks possible using the fewest resources, so it would be absurd to have a better solution with these properties. This idea is employed in Theorem 1.3.

**Theorem 1.3.** *If there are valid solutions for a target 𝑃 , then there exists at least a solution* (𝗌<sup>∗</sup>*,*𝗋 ∗) *with* 𝖯(𝗌<sup>∗</sup>*,*𝗋 ∗) ≤ *𝑃 composed only of maximal packings and that uses a minimal number of resources.*

**Proof.** First, if all stages are maximal packings, then, by definition, all stages have *<sup>𝑤</sup>*(*𝑠𝑖,𝑟𝑖*) <sup>≤</sup> *<sup>𝑃</sup>* , so 𝖯(𝗌<sup>∗</sup>*,*𝗋 ∗) <sup>≤</sup> *<sup>𝑃</sup>* . Second, for each task *𝜏𝑏* starting a stage, there is only a single maximal packing for consecutive tasks, so the solution is unique. Third and final, assume there is another solution (𝗌′ *,*𝗋 ′ ) composed only of maximal packings that require fewer resources than (𝗌<sup>∗</sup>*,*𝗋 ∗). They must differ in one of two ways: (𝗌′ *,*𝗋 ′ ) has a stateless stage (*𝑠𝑖,𝑟*′ *𝑖* ) with fewer resources than its equivalent in (𝗌<sup>∗</sup>*,*𝗋 ∗); or they have stages starting at different tasks.

The first scenario is a contradiction because (*𝑠𝑖,𝑟𝑖*) must be tight to be maximal, so no solution can take fewer than *𝑟𝑖* resources for stage *𝑠𝑖*. The second scenario is also a contradiction. Indeed, for a stage to start at a different task in both solutions requires a previous stage to have finished at a different task. Moreover, there is only a single maximal packing starting at a given task, so one of the solutions is not composed

![](1-s2.0-S0743731525000735-main_assets/_page_5_Diagram_2.jpeg)

<span id="page-5-0"></span>only of maximal packings. Consequently, the solution is unique and uses a minimal number of resources. □

Given a set of tasks, a number of resources *𝑅* and a target period *𝑃* , the obtained solution by PROBE is optimal for the given input since the maximal packing found has the minimal number of resources possible.

#### *4.2.4. Optimality of the solution*

The solution obtained by the whole algorithm is optimal: SOLVE does a binary search on the period P with PROBE testing if there is a valid solution for each case. The Theorem 1.4 is based on that.

**Theorem 1.4.** *Given a linear chain of N sequential tasks , the solution found by SOLVE,* (*𝑠*∗*,*𝗋 ∗) *has the minimal 𝑃 possible for 𝑅 resources.*

By combining Theorems [1.2](#page-4-0) and [1.3](#page-4-0), we can conclude that our PROBE function always finds optimal solutions as said by Theorem 1.4. As SOLVE always finds the minimal period, we can conclude that OTAC provides optimal solutions to this pipelined workflow scheduling problem.

#### **5. Experimental evaluation**

With the interest of fully exploring OTAC's advantages (i.e., low complexity and optimality), we have organized our experiments in three parts. We first evaluate the execution time of OTAC in comparison to the DP solution (Section [3.1\)](#page-3-0) and other heuristics. We then use simulation to explore the effects of scheduling a thousand different synthetic task chains. We end our experiments with a concrete streaming application use case using an implementation of the Digital Video Broadcasting – Second Generation (DVB-S2) [\[19](#page-11-0)] standard on AFF3CT [\[3\]](#page-11-0).

### *5.1. Experimental environment*

### *5.1.1. Workloads*

We use synthetic task chains for our **execution time** and **simulation** experiments. For the former, we generated chains with increasing numbers of tasks (2*<sup>𝑥</sup>* for 1 ≤ *𝑥* ≤ 12) with a maximum weight of 10000 and a stateless ratio (SR) (i.e., fraction of tasks that are stateless) of 0*.*2. We compute their schedulers for *𝑅* = 128 resources. For the latter, we generated a thousand task chains of 20 tasks each. Each task has a weight in μs taken randomly from a uniform distribution in the interval [100*,* 35000]. These parameters were chosen based on performance measurements and configuration over the original DVB-S2 chain. Additionally, for each chain, we vary their SR between zero and one with a step of 0*.*1 (i.e. two more tasks are stateless each step). We schedule them over *𝑅* = {5*,* 10*,* 15*,* 20*,* 25}.

Our **concrete use case** is based on a preexisting open-source implementation of **DVB-S2** [\[38](#page-11-0)]. DVB-S2 is a standard used for satellite transmission of video contents [\[19\]](#page-11-0). This standard is used for broadcasting services and television thanks to its wide range of channel coding and modulation options. We focus on DVB-S2's reception chain, as forward error code decoding is the most compute-intensive part of its process. We illustrate this chain in Fig. 2. The task weights were measured in our experimental platform for a frame packet with *𝐼* = 16 frames, processed by each task during each step, and *𝐾* = 14232 information bits transmitted per frame (MODCOD 2) [\[34](#page-11-0)]. The signal ratio is fixed to 4 dB. Each execution decodes 1*.*28 GB of data. We also consider an optimized manual schedule of the reception chain (built for a different multicore machine) as a baseline for comparison.

# *5.1.2. Scheduling algorithms*

For this evaluation, we have chosen to employ algorithms from the state of the art (Nicol) or to adapt ourselves greedy approaches seen in practical contexts (see Section [2.4\)](#page-1-0). We have avoided the ILP approaches

**Fig. 2.** DVB-S2's reception chain. Task names (adapted from [\[34\]](#page-11-0)) and weights (rounded values in μs) are provided. Solid (resp., dashed) lines represent stateful (resp. stateless) tasks.

proposed in the context of StreamIt due to their complexity and difference in constraints (DAGs instead of chains, general mappings instead of interval mapping). The chosen schedulers (besides **DP** and **OTAC**) are the following:

- **Nicol** [\[22,10](#page-11-0)]: optimal algorithm for pipelining-only.
- **RPTm**: inspired by GNU Radio's Thread Per Block scheduler [\[15](#page-11-0)], it tries to set one resource per task. If *𝑅<𝑁*, it greedily fuses together the neighboring stages that have the smallest combined weight. Stateless stages are merged together at the end of the algorithm to share resources.
- **RBm**: a recursive-bipartitioning-based scheduler similar to the fusion transformations in StreamIt [\[31\]](#page-11-0). It partitions the chain into two parts with similar weight and provides them with a proportional part of the resources. It employs the same merging strategy of RPTm when finishing.

### *5.1.3. Hardware and software*

Experiments were executed on a single server with two 18-core Intel Xeon Skylake Gold 6240 processors at 2.6 GHz, 192 GB of DDR4 DRAM at 2933 MT/s, and 1 TB of local storage with a SATA Seagate ST1000NX0443 at 7.2 krpm. This kind of processor is representative to what is found in servers connected to antennas for SDR applications. The server runs CentOS release 7.6.1810 with kernel 3.10.0-957.el7.x86\_64. We used AFF3CT v3.0.2, StreamPU v1.5.0, GCC v12.2.0, and Python v3.8.0. For the DVB-S2 experiments, threads were pinned using hwloc v2.7.0.

#### *5.2. Execution time results*

The execution time of the schedulers plays a role for scalability (future longer chains and larger platforms) and flexibility (for the adaptation of SDR systems to meet different needs at run time). Fig. [3](#page-6-0) shows the execution times according to the number of tasks for all aforementioned algorithms. Each point represents the average times obtained over thirty randomly generated chains. Error bars represent their standard deviation.

At a first glance, we can notice that DP's execution time grows quickly with the number of tasks. Its time complexity in *𝑂*(*𝑁*2*𝑅*2) makes it prohibitive to quickly compute schedules for SDR chains. For instance, all other algorithms take four orders of magnitude less time to execute for *𝑁* = 64 (where we have stopped its measurements). Meanwhile, OTAC finds the same optimal solutions under 5 *𝑚𝑠*. For comparison with our use case (Section [5.4](#page-7-0)), this would allow OTAC to compute a schedule in the time one frame is processed, making it compatible with SDR's real-time constraints.

Among the other schedulers, the only one to surpass the one second barrier is RPTm. As the number of tasks exceeds the number of resources

<span id="page-6-0"></span>![](1-s2.0-S0743731525000735-main_assets/_page_6_Figure_2.jpeg)

**Fig. 3.** Execution time of schedulers (in s) in function of *𝑁* for R=128 and SR=0.2.

(*𝑅* = 128), the fusion operation after the algorithm has to enumerate every possible stage merger and find the one with minimal weight, which leads to the increased execution time.

As these results have shown, OTAC achieves execution times that are competitive with non-optimal heuristics and compatible with SDR's needs. We move next to a comparison of their schedules.

#### *5.3. Simulation results*

# *5.3.1. Optimal solutions*

Our simulation experiments aim at comparing schedulers in terms of throughput and resource utilization. As expected, OTAC always obtained the maximum throughput with minimal resource utilization. We summarize the 55000 schedules per algorithm in Fig. [4](#page-7-0) in comparison to OTAC. Each row holds the results for a given scheduler. Each figure presents the results for a given *𝑅*. Each column in a figure counts the number of **optimal** schedules, schedules with maximal throughput that use resources in **excess**, and **suboptimal** schedules, adding up to 1000 schedules.

Fig. [4](#page-7-0) provides several insights on the schedulers' behavior. RPTm finds more solutions with **maximal throughput** (*optimal*+*excess*) as the number of available resources increases. In general, it is easier to find the best solutions when fewer stages have to be merged due to a lack of resources. RPTm tends to find fewer maximal throughput solutions when SR increases. RPTm bases the number of replicas of a pipeline stage on the number of stateless tasks in it (instead of the tasks' weights), leading to suboptimal schedules.

RBm behaves similarly to RPTm in many ways: merging improves performance, fewer maximal throughput solutions are found when SR increases, optimal solutions are found when all tasks are stateless. In the tested scenarios, RBm is less effective than RPTm in general, except for the cases with very few resources (*𝑅* =5). Here, RBm is able to find 2074 optimal solutions (18*.*9% of the cases) whereas RPTm only finds 1393 (12*.*7%). These results are biased by the 1000 optimal solutions found when all tasks are stateless.

Nicol shows a very different behavior. Firstly, it tends to find optimal solutions less often when *𝑅* increases. With more resources, the potential for performance gains through replication is higher. This also explains the decrease in optimal solutions found with the increase in SR (with zero optimal solutions for SR = 1*.*0). Still, in situations where pipelining is more important than replication (few resources or low SR), Nicol finds optimal solutions. For instance, for *𝑅* =5, Nicol finds all optimal solutions for SR *<* 0*.*5, and about 97*.*7% of them for scenarios in this SR range and *𝑅* = 10.

Overall, these results quantify how difficult it can be to find an optimal schedule when pipelining and replication are involved, but they do not qualify how good or bad the other schedules are. We explore this in the next sections.

# *5.3.2. Resources used*

We study the different numbers of resources used by OTAC, RBm, and Nicol for *𝑅* = 20 and SR =0*.*5 and 0*.*9 in Fig. [5](#page-8-0). In these histograms, each bar counts the number of optimal, excess, and suboptimal solutions found with a given number of resources. RPTm is not illustrated, as it always used 20 resources.

When considering the solutions obtained with OTAC, it is noticeable that most solutions require fewer than 20 resources. For SR =0*.*5 (resp., 0*.*9), OTAC uses an average of 14*.*8 (resp., 16*.*3) resources, with only 23 (resp., 330) schedules using all 20 resources available. When the SR is higher, OTAC profits from the higher replication potential and ends up using more resources for a higher throughput.

RBm tends to use more resources than necessary. For SR =0*.*5, it uses an average of 18*.*4 resources, while only achieving 431 maximal throughput solutions. This represents about 3*.*6 (24*.*3%) more resources than OTAC. For SR =0*.*9, these values increase to an average of 19*.*7 resources for 461 maximal throughput solutions.

Nicol tends to underutilize resources. As shown in Fig. [5](#page-8-0), it computes the same schedule regardless of SR. On average, Nicol uses 14*.*2 resources here. This leads to 516 maximal throughput solutions for SR =0*.*5, but only 92 such solutions for SR =0*.*9.

These results reinforce the importance of scheduling with the right number of resources: too many resources lead to wastage, while too few lead to suboptimal throughput.

# *5.3.3. Throughput achieved*

Considering that each task processes only one frame at a time (differently from DVB-S2), we explore the throughput achieved for the task chains with SR =0*.*5 in two scenarios: with *𝑅* = 10 and *𝑅* = 20. We illustrate these results in Fig. [6](#page-8-0), where the figures on the left represent the throughput of OTAC in frames per second (FPS), while the other figures represent the throughput difference between OTAC and other schedulers.<sup>3</sup> We can see that the average throughput obtained by OTAC increases when more resources are available (from 223 to 315 FPS — a factor of 1*.*41). While it uses almost all resources for scheduling tasks when *𝑅* = 10, the situation changes when *𝑅* = 20 (see Fig. [5](#page-8-0)). As schedules become more limited by the stateful tasks' weights, the results become more concentrated to the left of the histogram.

RBm finds the fewest maximal throughput solutions in both scenarios, while showing a broad distribution of performance losses, with an average of 57*.*17 and 62*.*38 fewer FPS than OTAC for *𝑅* = 10 and 20, respectively, when only considering suboptimal solutions. These differences improve to 56*.*42 and 35*.*49 fewer FPS when all solutions are considered, which is still 11% less FPS at best.

Nicol found 804 optimal solutions when *𝑅* = 10, leading to a low count of suboptimal solutions. It achieved an average of 14*.*36 fewer FPS than OTAC on its suboptimal solutions, and an average of 2*.*80 fewer FPS over all schedules. Yet, these differences increased to 31*.*41 and 15*.*20 when *𝑅* = 20 (about 5% fewer than OTAC).

Finally, RPTm shows an improving performance with the increase in the number of resources. It achieved an average of 21*.*52 fewer FPS than OTAC for suboptimal solutions, and of 18*.*40 fewer FPS over all solutions for *𝑅* = 10. These differences change to 31*.*50 and 7*.*59 fewer FPS when *𝑅* = 20. Although the range and magnitude of the performance differences increase when more resources are available, more solutions achieve maximal throughput (from 145 to 759), leading to a smaller av-

<sup>3</sup> Considering suboptimal schedules only, as maximal throughput schedules would only increase the bar at zero.

<span id="page-7-0"></span>![](1-s2.0-S0743731525000735-main_assets/_page_7_Figure_2.jpeg)

**Fig. 4.** Simulation: number of solutions of different qualities for different schedulers, *𝑅*, and *𝑆𝑅* compared to OTAC. *Optimal* means maximum throughput with minimum resources. *Excess* means maximum throughput with extra resources.

erage difference. Still, in the case of RPTm, these improvements come at the cost of resource wastage.

Overall, **our simulation results have highlighted how arbitrarily easy or difficult it can be for other schedulers to find optimal solutions**. The quality of their solutions strongly depends on the characteristics of the task chain and the number of resources available, while OTAC is able to handle all scenarios optimally. The next section explores how these points translate to a real communication chain.

# *5.4. DVB-S2 standard results*

Fig. [7](#page-9-0) shows the results obtained for DVB-S2's reception chain. Full lines represent the simulated maximum throughput each scheduler could achieve based without overhead. Dotted lines represent the average throughput obtained with different numbers of resources over ten executions. A few points are missing for RBm (*𝑅* = {10*,* 11*,* 14*,* 15*,* 16}) because its schedules were not achievable. Some successive tasks in DVB-S2 must remain in the same pipeline stage. But, as this constraint is not visible at the scheduler level, RBm is unable to enforce this rule. Additionally, as the maximum throughput achievable by all schedulers plateaus after a certain number of resources (e.g., at *𝑅* = 18 for OTAC), we limited our experiments to fewer than 36 resources in most cases to avoid overloading the server.

Fig. [7](#page-9-0) shows that OTAC and RBm achieve the highest throughput, while RPTm and Nicol find suboptimal schedules. The hand-tuned baseline achieves a performance similar to OTAC but requires almost twice more resources. We can also notice a 7% gap between the best expected throughput (47*.*17 Mbps) and the one achieved by OTAC with *𝑅* = 18 (43*.*86 Mbps, on average). Among the sources of this gap is the synchronization overhead of managing a pipelined and replicated task chain, not explicitly considered in our model.

**Table 1** DVB-S2: Best schedules, throughput (Mbps), and number of resources for the different algorithms.

| (   𝗌   , 𝗋 ) Sim. 𝑇 OTAC         | 𝑇𝑎𝑣𝑔  | 𝑇𝑚𝑒𝑑  | 𝑅  | / 𝑅 ′ |
|-----------------------------------|-------|-------|----|-------|
| ((4,1,5,7,2), (1,1,1,14,1)) 47.17 | 43.86 | 43.95 | 18 | / 18  |
| 26.21                             | 25.26 | 25.23 | 18 | / 18  |
| 47.17                             | 43.98 | 44.01 | 25 | / 24  |
| ((15,1,1,2), (1,1,1,1)) 6.66      | 6.58  | 6.58  | 4  | / 4   |
| 47.17                             | 42.3  | 44.58 | 35 | / 35  |

Table 1 provides more details about the best results achieved by the different algorithms. We use the notation |𝗌| to represent the number of tasks in each stage. We include here the simulated throughput, and also their average and median values. Nicol achieves the lowest throughput by not replicating the task with the highest weight (34183*.*9 μs in Fig. [2\)](#page-5-0). Meanwhile, OTAC, RBm and the baseline are limited by the highest weight among *stateful* tasks (4861 μs), leading to a 7× higher throughput.

When comparing the best solutions found by the algorithms using the Mann-Whitney U test with 5% confidence, we cannot say that OTAC and RBm perform differently (p-value =0*.*73), in spite of RBm using 6 more resources (33% in excess). OTAC and the baseline show statisti

<span id="page-8-0"></span>![](1-s2.0-S0743731525000735-main_assets/_page_8_Figure_2.jpeg)

**Fig. 5.** Simulation: histograms of number of resources used (*𝑅*′ ) for the schedules from OTAC, RB, RBm, and Nicol for *𝑅* = 20 and SR =0*.*5 (left) and 0*.*9 (right). Vertical axes at different scales.

![](1-s2.0-S0743731525000735-main_assets/_page_8_Figure_4.jpeg)

**Fig. 6.** Simulation: histograms of throughput in terms of frames per second achieved by OTAC (left) for *𝑅* = 10 and *𝑅* = 20 and SR =0*.*5; throughput difference between OTAC and RPTm, RBm, and Nicol for the instances where they find suboptimal schedules. Axes at different scales depending on the histogram.

cally different results (p-value =0*.*009), with the baseline achieving a median throughput 0*.*6 Mbps above OTAC. As OTAC only replicates the fourth pipeline stage enough so that its weight (4790*.*8 μs) is below the one of its second stage, we believe its solution to be more sensitive to fluctuations in task latency. However, this difference does not justify the 17 extra resources used by the baseline.

<span id="page-9-0"></span>![](1-s2.0-S0743731525000735-main_assets/_page_9_Figure_2.jpeg)

**Fig. 7.** DVB-S2: throughput in Mbps as a function of the number of available resources for different schedulers.

#### **6. Concluding remarks**

In this article, we considered the problem of scheduling pipelined and replicated task chains on homogeneous computing resources for SDR applications. Based on the state of these tasks, we have proposed a dynamic programming-based optimal solution, and OTAC, a greedy scheduler that maximizes throughput while minimizing resource usage. We have shown that OTAC finds solutions in *𝑂*(log(*𝑤*max*𝑃* )*𝑁*), and we have proved its optimality.

Through an extensive experimental evaluation using both simulation and the DVB-S2 communication standard, we have shown how OTAC outperforms other strategies. Our simulation results have highlighted how arbitrarily easy or difficult it can be for other schedulers to find optimal solutions, while OTAC always does so. The experiments with DVB-S2 have shown that OTAC achieves almost 44 Mbps over 18 cores, which is 7% from the limit without overhead, while it uses down to 51% of the resources of a hand-tuned solution. The execution time of OTAC is competitive compared to other algorithms and much smaller than the DP solution.

For SDR systems, OTAC focuses on pipelined workflow scheduling problems for linear task chains, a limited aspect of these systems. It assumes that resources are identical, so it cannot benefit from more heterogeneous platforms. Finally, OTAC has been evaluated as an offline method, but a more dynamic approach for dynamic weight remains possible, combining a detection of non-optimality with a quick re-execution of OTAC.

We thus plan to investigate how to adapt OTAC, or propose new solutions, to different shapes of task graphs and for heterogeneous platforms (e.g., uniform resources with various clock frequencies or platforms with accelerators). We aim to integrate communication weights in our model to handle more distributed environments. Finally, we will study the problem of scheduling multiple task chains over shared resources with different optimization objectives (e.g., maximum sum of throughput, max-min fairness).

# **CRediT authorship contribution statement**

**Diane Orhan:** Writing -- review & editing, Writing -- original draft, Visualization, Validation, Software, Methodology, Investigation, Conceptualization. **Laércio Lima Pilla:** Writing -- review & editing, Writing – original draft, Visualization, Supervision, Methodology, Investigation, Conceptualization. **Denis Barthou:** Writing -- review & editing, Writing – original draft, Supervision, Resources, Conceptualization. **Adrien Cassagne:** Writing -- review & editing, Validation, Software, Investigation. **Olivier Aumage:** Writing -- review & editing, Supervision, Investigation, Conceptualization. **Romain Tajan:** Writing -- review & editing, Validation, Software. **Christophe Jégo:** Writing -- review & editing, Supervision, Conceptualization. **Camille Leroux:** Writing -- review & editing, Software.

# **Declaration of competing interest**

The authors declare that they have no known competing financial interests or personal relationships that could have appeared to influence the work reported in this paper.

#### **Appendix A. Details regarding our optimal solution using dynamic programming**

In this section, we elaborate on different aspects regarding the optimal solution mentioned in [3.1](#page-3-0). We start by displaying a standard implementation of the dynamic programming scheme that can be computed in *𝑂*(*𝑁*2*𝑅*2) time and *𝑂*(*𝑁𝑅*) space for *𝑁* tasks and *𝑅* resources in Appendix A.1. We then provide a short proof of this algorithm's optimality in Appendix [A.2.](#page-10-0) We finish by discussing some optimization possibilities to reduce the complexity of this solution in Appendix [A.3](#page-10-0), and showing how this optimized version performs against the standard dynamic programming implementation and OTAC in Section Appendix [A.4](#page-10-0).

# *A.1. Standard dynamic programming implementation*

We provide a dynamic programming implementation of Eq. ([3](#page-3-0)) (Section [3.1\)](#page-3-0) in Algorithm [3.](#page-10-0) It employs three support matrices to build a solution: Time, Interval, and Resources. Time stores the minimal period found for a given number of tasks *𝑖* and number of resources *𝑟* (i.e., 𝖯∗(*𝑖, 𝑟*)). Resources store the minimal number of resources used to achieve that period. Interval stores how many tasks are packed in the stage that finishes with task *𝜏𝑖*. This information is used when rebuilding the schedule that achieved the aforementioned period.

<span id="page-10-0"></span>DP first computes the solutions that keep all considered tasks in a single stage (lines 5--10). Then, for increasing final task index *𝑖* and number of resources *𝑟* (lines 11--12), the algorithm tries all possible starting points for the last stage (task *𝜏𝑗*+1) and all possible resource distributions between this last stage and the previous ones (lines 13--14), and it stores the solution with minimal period and number of used resources in the support matrices (lines 17--20). By its end, DP goes through all solutions for *𝑁* tasks and increasing numbers of resources, and returns the one with the minimal period (lines 22--25).

#### **Algorithm 3** DP implementation in *𝑂*(*𝑁*2*𝑅*2).

```
Output: Minimal period 𝑃 , minimal used resources 𝑅′
1: for 𝑖 ∈ [1,𝑁] , 𝑟 ∈ [0,𝑅] do ⊳ Initializes the solution matrix
2: Time[𝑖][𝑟] ← ∞ ⊳ Minimal maximum period
3: Interval[𝑖][𝑟] ← 0 ⊳ Number of tasks in the stage
4: Resources[𝑖][𝑟] ← ∞ ⊳ Number of resources used in the stage
5: for 𝑖 ∈ [1,𝑁] do ⊳ First solutions with intervals starting at 𝜏1
6: for 𝑟 ∈ [1,𝑅] do
7: 𝑟′ ← 𝑟 if [𝜏1,𝜏𝑖]∩ 𝐹 =∅ else 1 ⊳ Stateless stages can only use 1
resource
8: Time[𝑖][𝑟] ← 𝑤([𝜏1,𝜏𝑖],𝑟′
) ⊳ Weight with all tasks in the interval
9: Interval[𝑖][𝑟] ← 𝑖 ⊳ Stage includes 𝑖 tasks
10: Resources[𝑖][𝑟] ← 𝑟′ ⊳ and uses 𝑟′ resources
11: for 𝑖 ∈ [2,𝑁] do ⊳ Main loops
12: for 𝑟 ∈ [2,𝑅] do ⊳ 𝖯∗(𝑖, 𝑟)=
13: for 𝑗 ∈ [1,𝑖 − 1] do ⊳ min1≤𝑗<𝑖
14: for 𝑞 ∈ [1,𝑟 − 1] do ⊳ min0<𝑞<𝑟
15: 𝑟′ ← 𝑟 − 𝑞 if [𝜏𝑗,𝜏𝑖]∩ 𝐹 =∅ else 1 ⊳ Stateless stages can only
use 1 resource
16: 𝑡 ← max(Time[𝑗][𝑞],𝑤([𝜏𝑗+1,𝜏𝑖],𝑟′
17: if 𝑡< Time[𝑖][𝑟] or (𝑡 = Time[𝑖][𝑟] and 𝑟< Resources[𝑖][𝑟])
then
18: Time[𝑖][𝑟] ← 𝑡 ⊳ Best solution so far
19: Interval[𝑖][𝑟] ← 𝑖 − 𝑗
20: Resources[𝑖][𝑟] ← 𝑟′
21: 𝑃 ← Time[𝑁][1], 𝑅′ ← 1 ⊳ Finds the minimal period among solutions
22: for 𝑟 ∈ [2,𝑅] do
23: if Time[𝑁][𝑟] <𝑃 then
24: 𝑃 ← Time[𝑁][𝑟], 𝑅′ ← 𝑟
25: return 𝑃,𝑅′
```

### *A.2. Optimality proof*

The optimality of DP can be demonstrated by induction by combining elements from Eq. [\(3\)](#page-3-0) and Algorithm 3. We cover the base case and the induction step in Lemmas 1.5 and 1.6 for a given number of resources *𝑟*. We combine both Lemmas in Theorem 1.7 to finalize the proof.

**Lemma 1.5.** *The solution for* 𝖯∗(1*,𝑟*) *is optimal.*

**Proof.** The only possible solutions for 𝖯∗(1*,𝑟*) include a single pipeline stage using up to *𝑟* resources. Given the way the weight of a pipeline stage is computed (Eq. ([1](#page-3-0))), the optimal solution depends if task *𝜏*<sup>1</sup> is stateful or stateless. If stateful, the task can only benefit from a single resource (i.e., more resources would be wasted as they would not reduce its weight). Meanwhile, if stateless, the stage will achieve its minimal weight by using all *𝑟* resources. Both scenarios are contemplated in the computation of 𝖯∗(1*,𝑟*) in Eq. [\(3\)](#page-3-0), therefore it is optimal in period. Algorithm 3 computes these solutions in its second loop (lines 5--10) for *𝑖* =1, taking care to only use the best number of resources *𝑟*′ (line 7), therefore it is also optimal in the number of resources used. □

**Proof.** The period of 𝖯∗(*𝑖, 𝑟*) is equal to the value of the minimum period among all possible starts for the stage finishing in *𝜏𝑗* using all possible resource distributions (Eq. [\(3\)](#page-3-0), lines 5--20 in Algorithm 3). It would be contradiction to consider the existence of another schedule with a smaller period for two reasons: it would require having a value for the period that is smaller than the minimum of all possible solution, or a suboptimal 𝖯∗(*𝑗,𝑞*). Therefore, the solution is optimal in regards of its period.

Regarding the number of resources used, Algorithm 3's support matrices only stores solutions that use the smallest number of resources possible for a given period (line 17). It also returns the solution that achieves the optimal period using the fewest resources possible (line 22 with increasing numbers of resources), therefore the solution is also optimal in the number of resources used. □

**Theorem 1.7.** *DP achieved optimal solutions regarding the period achieved and the number of cores used.*

**Proof.** Lemmas 1.5 and 1.6 prove the optimality of the base case and the inductive step, so DP is optimal. □

# *A.3. Dynamic programming optimization*

Considering that 𝖯∗(*𝑖, 𝑟*) represents the best period achieved when mapping tasks from *𝜏*<sup>1</sup> to *𝜏𝑖* using up to *𝑟* resources, we can analyze its behavior to avoid useless computation in Algorithm 3. More precisely, we can see that 𝖯∗(*,*) (and its equivalent Time[][]) monotonically increases with an increase in its first term and it monotonically decreases with an increase in its second term. This can be easily rationalized: considering more tasks (first term) can only lead to equal or larger periods, while considering more resources (second term) can only lead to equal or smaller periods. Using these properties, we can reduce the search in the whole of a *𝑂*(*𝑁𝑅*) space of previous solutions to a path in this space can considers only up to *𝑂*(*𝑁* + *𝑅*) solutions, leading to a final time complexity in *𝑂*(*𝑁𝑅*(*𝑁* + *𝑅*)) instead of the previous *𝑂*(*𝑁*2*𝑅*2) one. We provide some insights of how this can be done next.

When computing 𝖯∗(*𝑖, 𝑟*), two factors play a role in the achieved period for a given solution that start its last stage at task *𝜏𝑗*+1 with *𝑟* − *𝑞* resources (Eq. [\(3\)](#page-3-0)), namely 𝖯∗(*𝑗,𝑞*) and *<sup>𝑤</sup>*([*𝜏𝑗*+1*,𝜏𝑖*]*,𝑟* − *<sup>𝑞</sup>*). We will refer to them here as the previous stages' best period and the weight of the last stage, respectively. In order to minimize the maximum value between these two factors, two options are possible. If the previous stages' best period is the limiting factor, we can try to move one task from the previous stages to the last stage (i.e., decrease *𝑗* by one) in order to reduce its value. This has the potential side effect of increasing the weight of the last stage, as it will now include an additional task. Meanwhile, if the weight of the last stage is the limiting factor, we can try to move one resource from the previous stages to the last stage (i.e., decrease *𝑞* by one), with the potential side effect of increasing the previous stages' best period. Using these properties, we could substitute part of the main loop in Algorithm 3 (lines 13--20) to start a search for the minimal period with *𝑗* = *𝑖* −1 and *𝑞* = *𝑟* −1, and update these indexes based on the values of the previous stages' best period and the weight of the last stage. The search can stop if the values of the two factors are equal (i.e., no improvement to their maximum value will happen by shifting weights around), or when *𝑗<* 1 or *𝑞<* 1. Finally, it may be possible to transform this sequential search to a binary search, which would further reduce the time complexity of the algorithm to *𝑂*(*𝑁𝑅*log *𝑁* log*𝑅*).

# *A.4. Execution time results*

The execution time of the dynamic programming algorithms is a good indicator for their scalability regarding the chain parameters. Fig. [A.1](#page-11-0) shows the execution time in function of the chain length, between 1 and 8192 tasks with a constant number of resources *𝑅* = 128

<span id="page-11-0"></span>![](1-s2.0-S0743731525000735-main_assets/_page_11_Figure_2.jpeg)

- **Fig. A.1.** Execution time (in s) of schedulers DP, DP optimized (DP+) and OTAC in function of the chain length N for R=128. for the dynamic programming algorithm (DP), the optimized dynamic programming algorithm optimized (DP+from Appendix [A.3](#page-10-0)) and OTAC. This experiment is similar to the one in Section [5.2](#page-5-0) but here we only consider optimal algorithms. Each point represents the average time among 20 random generated chains with a stateful ratio (SR) of 0*.*2. The error bar represents the standard deviation. In the same way as in Fig. [3](#page-6-0), DP's execution time grows quicker than the other two algorithms. We also choose not to go further than *𝑁* = 64 tasks as it would take more than 10<sup>3</sup> s per iteration. DP+'s execution time also grows quicker than OTAC but in a relatively slower pace than DP. For instance, at *𝑁* = 64 DP takes in average 87 s while DP+ takes 0*.*120 s and OTAC 0*.*001 s. **Data availability** Data will be made available on request. **References** [1] M. Palkovic, J. Declerck, P. [Raghavan,](http://refhub.elsevier.com/S0743-7315(25)00073-5/bibD55682925871DE903E73B828E3C0F6B3s1) A. Dejonghe, L. Van der Perre, Dart -a high level [software-defined](http://refhub.elsevier.com/S0743-7315(25)00073-5/bibD55682925871DE903E73B828E3C0F6B3s1) radio platform model for developing the run-time controller, in: 2011 IEEE [International](http://refhub.elsevier.com/S0743-7315(25)00073-5/bibD55682925871DE903E73B828E3C0F6B3s1) Conference on Acoustics, Speech and Signal Processing (ICASSP), 2011, pp. [1617--1620.](http://refhub.elsevier.com/S0743-7315(25)00073-5/bibD55682925871DE903E73B828E3C0F6B3s1) [2] ETSI 3GPP - TS 38.212, Multiplexing and Channel Coding (2018). [3] A. [Cassagne,](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib6E05B9BBE99BE2E8C3FCAB5E2BDC680Cs1) R. Tajan, O. Aumage, C. Leroux, D. Barthou, C. Jégo, A DSEL for high throughput and low latency [software-defined](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib6E05B9BBE99BE2E8C3FCAB5E2BDC680Cs1) radio on multicore CPUs, Concurr. [Comput.](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib6E05B9BBE99BE2E8C3FCAB5E2BDC680Cs1) Pract. Exp. 35 (23) (2023) e7820. [4] A. [Karlsson,](http://refhub.elsevier.com/S0743-7315(25)00073-5/bibD2330C4FD5E2E82FCDD64165A8D95126s1) J. Sohl, J. Wang, D. Liu, ePUMA: A unique memory access based parallel DSP processor for SDR and CR, in: 2013 IEEE Global [Conference](http://refhub.elsevier.com/S0743-7315(25)00073-5/bibD2330C4FD5E2E82FCDD64165A8D95126s1) on Signal and [Information](http://refhub.elsevier.com/S0743-7315(25)00073-5/bibD2330C4FD5E2E82FCDD64165A8D95126s1) Processing, 2013, pp. 1234--1237. [5] B. Le Gal, C. Jego, [High-throughput](http://refhub.elsevier.com/S0743-7315(25)00073-5/bibE2A433EF4B0343A246B1246384772AB7s1) multi-core LDPC decoders based on x86 processor, IEEE Trans. Parallel Distrib. Syst. 27 (5) (2016) [1373--1386.](http://refhub.elsevier.com/S0743-7315(25)00073-5/bibE2A433EF4B0343A246B1246384772AB7s1) [6] M.R. [Maheshwarappa,](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib5548D2F22F71213433ABA4AB9C5FE73As1) M. Bowyer, C.P. Bridges, Software Defined Radio (SDR) architecture to support multi-satellite [communications,](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib5548D2F22F71213433ABA4AB9C5FE73As1) in: 2015 IEEE Aerospace Con[ference,](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib5548D2F22F71213433ABA4AB9C5FE73As1) 2015, pp. 1--10. [7] G.V. Research, Software defined radio market size, share & trends analysis report by type (general purpose radio, tetra), by component, by frequency band, by platform, by end-use, by region, and segment forecasts, 2023
- 2030, [https://www.grandviewresearch.com/industry-analysis/software-defined](https://www.grandviewresearch.com/industry-analysis/software-defined-radio-sdr-market)[radio-sdr-market,](https://www.grandviewresearch.com/industry-analysis/software-defined-radio-sdr-market) 2024. [8] M. Kudlur, S. Mahlke, [Orchestrating](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib9F4988A46C36781658209AB57CE1E7CCs1) the execution of stream programs on multicore platforms, in: Proceedings of the 29th ACM SIGPLAN Conference on [Programming](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib9F4988A46C36781658209AB57CE1E7CCs1) Language Design and [Implementation,](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib9F4988A46C36781658209AB57CE1E7CCs1) PLDI'08, Association for Computing Machinery, New York, NY, USA, 2008, pp. [114--124.](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib9F4988A46C36781658209AB57CE1E7CCs1) [9] S. Bokhari, [Partitioning](http://refhub.elsevier.com/S0743-7315(25)00073-5/bibED535C3EBE7A89A9D914F2CE762BB3A3s1) problems in parallel, pipeline, and distributed computing, IEEE Trans. [Comput.](http://refhub.elsevier.com/S0743-7315(25)00073-5/bibED535C3EBE7A89A9D914F2CE762BB3A3s1) 37 (1) (1988) 48--57. [10] A. Pınar, C. Aykanat, Fast optimal load balancing algorithms for 1D [partitioning,](http://refhub.elsevier.com/S0743-7315(25)00073-5/bibAEF7E92457DA1CE38F58F09E378138BBs1) J. Parallel Distrib. Comput. 64 (8) (2004) [974--996.](http://refhub.elsevier.com/S0743-7315(25)00073-5/bibAEF7E92457DA1CE38F58F09E378138BBs1) [11] A. Benoit, Y. Robert, Complexity results for throughput and latency [optimization](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib0F0ECD3FE1C51F33B2D4DDE13DFD58E8s1) of replicated and data-parallel workflows, [Algorithmica](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib0F0ECD3FE1C51F33B2D4DDE13DFD58E8s1) 57 (4) (2010) 689--724. [12] W. Che, A. Panda, K.S. Chatha, [Compilation](http://refhub.elsevier.com/S0743-7315(25)00073-5/bibC53BED04B2FC8B02C02794EB3B13F0F2s1) of stream programs for multicore processors that incorporate scratchpad memories, in: Design, [Automation](http://refhub.elsevier.com/S0743-7315(25)00073-5/bibC53BED04B2FC8B02C02794EB3B13F0F2s1) & Test in Europe Conference & Exhibition, 2010, pp. [1118--1123.](http://refhub.elsevier.com/S0743-7315(25)00073-5/bibC53BED04B2FC8B02C02794EB3B13F0F2s1) [13] Y. Yi, W. Han, X. Zhao, A.T. Erdogan, T. Arslan, An ILP [formulation](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib2CA1FDCA0827CB9E882F82D22A36C69Es1) for task mapping and scheduling on multi-core [architectures,](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib2CA1FDCA0827CB9E882F82D22A36C69Es1) in: Design, Automation & Test in Europe [Conference](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib2CA1FDCA0827CB9E882F82D22A36C69Es1) & Exhibition, 2009, pp. 33--38. [14] N. Gayen, J. Ax, M. [Flasskamp,](http://refhub.elsevier.com/S0743-7315(25)00073-5/bibE3711DF728711ED9735E919747DA17F1s1) C. Klarhorst, T. Jungeblut, M. Tang, W. Kelly, Scalable mapping of streaming [applications](http://refhub.elsevier.com/S0743-7315(25)00073-5/bibE3711DF728711ED9735E919747DA17F1s1) onto MPSoCs using optimistic mixed integer linear [programming,](http://refhub.elsevier.com/S0743-7315(25)00073-5/bibE3711DF728711ED9735E919747DA17F1s1) in: 2018 26th Euromicro International Conference on Parallel, Distributed and [Network-based](http://refhub.elsevier.com/S0743-7315(25)00073-5/bibE3711DF728711ED9735E919747DA17F1s1) Processing (PDP), 2018, pp. 348--352. [15] B. Bloessl, M. Müller, M. Hollick, [Benchmarking](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib0DB7846D6DB2D44240CF19311B7D0A90s1) and profiling the GNU radio scheduler, in: 9th GNU Radio Conference (GRCon 2019), GNU Radio [Foundation,](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib0DB7846D6DB2D44240CF19311B7D0A90s1) [Huntsville,](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib0DB7846D6DB2D44240CF19311B7D0A90s1) AL, 2019. [16] S. Fan, Y. Rong, C. Meng, Z. Cao, S. Wang, Z. [Zheng,](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib01A6E501E7078FC753E78D0006CF2831s1) C. Wu, G. Long, J. Yang, L. Xia,
  - L. Diao, X. Liu, W. Lin, Dapple: a [pipelined](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib01A6E501E7078FC753E78D0006CF2831s1) data parallel approach for training large models, in: [Proceedings](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib01A6E501E7078FC753E78D0006CF2831s1) of the 26th ACM SIGPLAN Symposium on Principles and Practice of Parallel [Programming,](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib01A6E501E7078FC753E78D0006CF2831s1) PPoPP'21, Association for Computing Machinery, New York, NY, USA, 2021, pp. [431--445.](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib01A6E501E7078FC753E78D0006CF2831s1) [17] M.D. Cranmer, B.R. Barsdell, D.C. Price, J. Dowell, H. Garsden, V. Dike, T. [Eftekhari,](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib5AC9378C2603FD63CC39BDFA04F47607s1) A.M. Hegedus, J. Malins, K.S. [Obenberger,](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib5AC9378C2603FD63CC39BDFA04F47607s1) F. Schinzel, K. Stovall, G.B. Taylor, L.J. Greenhill, Bifrost: a [Python/C++framework](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib5AC9378C2603FD63CC39BDFA04F47607s1) for high-throughput stream processing in [astronomy,](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib5AC9378C2603FD63CC39BDFA04F47607s1) J. Astron. Instrum. 06 (04) (2017) 1750007. [18] J. Vaubaillon, C. Loir, C. Ciocan, M. [Kandeepan,](http://refhub.elsevier.com/S0743-7315(25)00073-5/bibE4FFE4A26AE827A498607065DE91B25Cs1) M. Millet, A. Cassagne, L. Lacassagne, P. Da Fonseca, F. Zander, D. [Buttsworth,](http://refhub.elsevier.com/S0743-7315(25)00073-5/bibE4FFE4A26AE827A498607065DE91B25Cs1) S. Loehle, J. Toth, S. Gray, A. [Moingeon,](http://refhub.elsevier.com/S0743-7315(25)00073-5/bibE4FFE4A26AE827A498607065DE91B25Cs1) N. Rambaux, A 2022 *𝜏*-herculid meteor cluster from an airborne experiment: automated detection, [characterization,](http://refhub.elsevier.com/S0743-7315(25)00073-5/bibE4FFE4A26AE827A498607065DE91B25Cs1) and consequences for meteoroids, Astron. [Astrophys.](http://refhub.elsevier.com/S0743-7315(25)00073-5/bibE4FFE4A26AE827A498607065DE91B25Cs1) 670 (2023) A86. [19] ETSI EN 302 307 V1.2.1, Digital Video Broadcasting (DVB); Second generation framing structure, channel coding and modulation systems for Broadcasting, Interactive Services, News Gathering and other broadband satellite applications(DVB-S2), 2009. [20] A. Benoit, U.V. [Çatalyürek,](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib6E39AA7244F64D9B2ADE9363777FE853s1) Y. Robert, E. Saule, A survey of pipelined workflow [scheduling:](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib6E39AA7244F64D9B2ADE9363777FE853s1) models and algorithms, ACM Comput. Surv. 45 (4) (08 2013). [21] M.A. Iqbal, [Approximate](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib0E37E1050147B210EDD09D8AA2232032s1) algorithms for partitioning and assignment problems, Tech. Rep., [1986.](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib0E37E1050147B210EDD09D8AA2232032s1) [22] D. Nicol, Rectilinear partitioning of irregular data parallel [computations,](http://refhub.elsevier.com/S0743-7315(25)00073-5/bibDDE2B2F1FAACF5508E7B883F0B5618AAs1) J. Parallel Distrib. Comput. 23 (2) (1994) [119--134.](http://refhub.elsevier.com/S0743-7315(25)00073-5/bibDDE2B2F1FAACF5508E7B883F0B5618AAs1) [23] K. Agrawal, A. Benoit, Y. Robert, Mapping linear workflows with [computation/com](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib3E57044843AD6F5F1F296512A34BF17Cs1)munication overlap, in: 2008 14th IEEE [International](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib3E57044843AD6F5F1F296512A34BF17Cs1) Conference on Parallel and [Distributed](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib3E57044843AD6F5F1F296512A34BF17Cs1) Systems, 2008, pp. 195--202. [24] Y.-K. Kwok, I. Ahmad, Static [scheduling](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib786275917C736F86E32E464B60BA544As1) algorithms for allocating directed task graphs to [multiprocessors,](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib786275917C736F86E32E464B60BA544As1) ACM Comput. Surv. 31 (4) (1999) 406--471. [25] N. [Vydyanathan,](http://refhub.elsevier.com/S0743-7315(25)00073-5/bibCFFAB12C99018782F49232F174C76855s1) U.V. Catalyurek, T.M. Kurc, P. Sadayappan, J.H. Saltz, Toward optimizing latency under [throughput](http://refhub.elsevier.com/S0743-7315(25)00073-5/bibCFFAB12C99018782F49232F174C76855s1) constraints for application workflows on clusters, in: A.-M. [Kermarrec,](http://refhub.elsevier.com/S0743-7315(25)00073-5/bibCFFAB12C99018782F49232F174C76855s1) L. Bougé, T. Priol (Eds.), Euro-Par 2007 Parallel Processing, Springer Berlin [Heidelberg,](http://refhub.elsevier.com/S0743-7315(25)00073-5/bibCFFAB12C99018782F49232F174C76855s1) Berlin, Heidelberg, 2007, pp. 173--183. [26] T. De Matteis, L. [Gianinazzi,](http://refhub.elsevier.com/S0743-7315(25)00073-5/bibE58BA435663326785EB7BDCB57ACCC25s1) J. de Fine Licht, T. Hoefler, Streaming task graph scheduling for dataflow [architectures,](http://refhub.elsevier.com/S0743-7315(25)00073-5/bibE58BA435663326785EB7BDCB57ACCC25s1) in: Proceedings of the 32nd International Symposium on [High-Performance](http://refhub.elsevier.com/S0743-7315(25)00073-5/bibE58BA435663326785EB7BDCB57ACCC25s1) Parallel and Distributed Computing, HPDC'23, Association for Computing [Machinery,](http://refhub.elsevier.com/S0743-7315(25)00073-5/bibE58BA435663326785EB7BDCB57ACCC25s1) New York, NY, USA, 2023, pp. 225--237. [27] G. Radio, GNU radio -- the free and open software radio ecosystem, [https://github.](https://github.com/gnuradio/gnuradio) [com/gnuradio/gnuradio,](https://github.com/gnuradio/gnuradio) 2023. [28] J. Mack, S. Gener, A. Akoglu, J. Holtom, A. Chiriyath, C. [Chakrabarti,](http://refhub.elsevier.com/S0743-7315(25)00073-5/bibC8B72CD35406A80021EB34363937EA46s1) D. Bliss, A. [Krishnakumar,](http://refhub.elsevier.com/S0743-7315(25)00073-5/bibC8B72CD35406A80021EB34363937EA46s1) A. Goksoy, U. Ogras, GNU radio and CEDR: runtime scheduling to [heterogeneous](http://refhub.elsevier.com/S0743-7315(25)00073-5/bibC8B72CD35406A80021EB34363937EA46s1) accelerators, in: Proceedings of the GNU Radio Conference, vol. 7, [2022.](http://refhub.elsevier.com/S0743-7315(25)00073-5/bibC8B72CD35406A80021EB34363937EA46s1) [29] J. Morman, M. Lichtman, M. Müller, The future of GNU radio: [heterogeneous](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib7E085A132C6773FDAF2405560C5F0EE3s1) computing, distributed processing, and [scheduler-as-a-plugin,](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib7E085A132C6773FDAF2405560C5F0EE3s1) in: IEEE Military Communications [Conference,](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib7E085A132C6773FDAF2405560C5F0EE3s1) 2022, pp. 180--185. [30] S.A. William Thies, Michal [Karczmarek,](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib8A5EC5A2A563F7165DDB5D1433CD6427s1) StreamIt: A Language for Streaming Applications, Lecture Notes in [Computer](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib8A5EC5A2A563F7165DDB5D1433CD6427s1) Science, 2002. [31] M.I. Gordon, W. Thies, M. [Karczmarek,](http://refhub.elsevier.com/S0743-7315(25)00073-5/bibE77C3EB6433846CD94D7EA57C750FF0Es1) J. Lin, A.S. Meli, A.A. Lamb, C. Leger, J. Wong, H. Hoffmann, D. Maze, S. [Amarasinghe,](http://refhub.elsevier.com/S0743-7315(25)00073-5/bibE77C3EB6433846CD94D7EA57C750FF0Es1) A stream compiler for [communication-exposed](http://refhub.elsevier.com/S0743-7315(25)00073-5/bibE77C3EB6433846CD94D7EA57C750FF0Es1) architectures, SIGPLAN Not. 37 (10) (2002) 291--303. [32] C. Glitia, P. Dumont, P. Boulet, Array-OL with delays, a domain specific [specification](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib39CBFB03F0A05118E04723EFBCFA0522s1) language for [multidimensional](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib39CBFB03F0A05118E04723EFBCFA0522s1) intensive signal processing, Multidimens. Syst. Signal [Process.](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib39CBFB03F0A05118E04723EFBCFA0522s1) 21 (2010). [33] A. Cassagne, R. Tajan, O. Aumage, D. Barthou, C. Leroux, C. Jégo, StreamPU: a DSEL for high throughput and low latency software-defined radio on multicore CPUs, Concurr. Comput. Pract. Exp. 35 (23) (2023) e7820, [https://doi.org/10.1002/cpe.](https://doi.org/10.1002/cpe.7820) [7820,](https://doi.org/10.1002/cpe.7820) [https://github.com/aff3ct/streampu.](https://github.com/aff3ct/streampu) [34] A. Cassagne, M. [Léonardon,](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib02930F7D09F93BF4EC8777117F14EB24s1) R. Tajan, C. Leroux, C. Jégo, O. Aumage, D. Barthou, A flexible and portable real-time DVB-S2 [transceiver](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib02930F7D09F93BF4EC8777117F14EB24s1) using multicore and SIMD CPUs, in: 2021 11th [International](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib02930F7D09F93BF4EC8777117F14EB24s1) Symposium on Topics in Coding (ISTC), 2021, pp. 1--5. [35] L.W. McVoy, C. Staelin, et al., Lmbench: portable tools for [performance](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib2E9960EAE7F4F01A07105B1C9FBDD565s1) analysis, in: USENIX Annual Technical [Conference,](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib2E9960EAE7F4F01A07105B1C9FBDD565s1) San Diego, CA, USA, 1996, pp. 279--294. [36] M. [Naghibzadeh,](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib892E28CB67B73BAB78E01844659BEBC4s1) New Generation Computer Algorithms, 2021, Available on Ama[zon.](http://refhub.elsevier.com/S0743-7315(25)00073-5/bib892E28CB67B73BAB78E01844659BEBC4s1) [37] D. Orhan, A. Cassagne, OTAC: source code, [https://github.com/aff3ct/streampu/](https://github.com/aff3ct/streampu/tree/develop/src/Scheduler/OTAC) [tree/develop/src/Scheduler/OTAC](https://github.com/aff3ct/streampu/tree/develop/src/Scheduler/OTAC), 2025. [38] A. Cassagne, M. Léonardon, R. Tajan, C. Leroux, DVB-S2 SDR transceiver, [https://](https://github.com/aff3ct/dvbs2) [github.com/aff3ct/dvbs2](https://github.com/aff3ct/dvbs2), 2023.

**Diane Orhan** received the M.Sc. degree in Computer Science from the University of Bordeaux in 2022. She is now Ph.D. student at the University of Bordeaux and is a member of the STORM team in the Inria centre at the University of Bordeaux. Her research is about scheduling applied to software-defined radio application.

**Laércio Lima Pilla** is a tenured Research Scientist working for the French National Centre for Scientific Research (CNRS) in the Laboratoire Bordelais de Recherche en Informatique (LaBRI). He is a member of the STORM team in the Inria centre at the University of Bordeaux. He obtained his Ph.D. from the Federal University of Rio Grande do Sul (UFRGS) and Univ. Grenoble Alpes in 2014. His research is mostly focused on scheduling algorithms for parallel and distributed systems. More information is available on his website at <https://www.labri.fr/perso/llimapilla/>.

![](1-s2.0-S0743731525000735-main_assets/_page_12_Picture_7.jpeg)

**Denis Barthou** is professor at the engineering school Bordeaux INP in France. He obtained a PhD from the University of Versailles St Quentin on dependency analysis in the polyhedral model. He obtained a position of assistant professor in the same university and was then appointed University professor at Bordeaux INP. He has over 20 years experience in HPC, in methods for parallel code optimization and tuning. Over the years, his research interests have focused on optimization, compilation and runtime systems for AI and high-performance computing applications.

![](1-s2.0-S0743731525000735-main_assets/_page_12_Picture_11.jpeg)

**Adrien Cassagne** received the M.Sc. degree in Computer Science from the University of Bordeaux, France, in 2013. He also received the Ph.D. degree in Computer Science from the University of Bordeaux in 2020. He is an Associate Professor at Sorbonne University (Paris, France) since 2021. His research interests are in the design of efficient and flexible software implementations and hardware architectures for specific domains (HPC, embedded systems). More precisely, he looks at different aspects of parallelism such as multi-node, multi-threading and vectorization.

![](1-s2.0-S0743731525000735-main_assets/_page_12_Picture_14.jpeg)

**Olivier Aumage** is a full time researcher at Inria and at the LaBRI computer science laboratory of the University of Bordeaux, France, since 2003; he is the head of Inria's STORM Team and of LaBRI's High Performance Runtime Systems Team; his main research topics include parallel runtime systems, programming models and languages for high performance computing applications.

**Dr. Romain Tajan** received his M.Sc.Eng. degree in electrical engineering from the Ecole Nationale Supérieure de l'Electronique et de ses Applications (ENSEA), Cergy-Pontoise, France, and an M.S. degree in image and signal processing from the University of Cergy-Pontoise, France, both in 2010. He earned his Ph.D. in electrical and computer engineering from the University of Cergy-Pontoise in 2013. From 2013 to 2014, he served as a Postdoctoral Researcher at CNES, working with the Signal and Communications Group of the IRIT Laboratory in Toulouse. In 2014, he joined Bordeaux INP as an Associate Professor. His research is conducted within the Signal and Image group of the IMS Laboratory. His research interests encompass signal processing for digital communications, waveform design, and channel coding.

![](1-s2.0-S0743731525000735-main_assets/_page_12_Picture_4.jpeg)

![](1-s2.0-S0743731525000735-main_assets/_page_12_Picture_5.jpeg)

**Christophe Jego** received the M.S. and Ph.D. degrees from the Université Rennes 1, Rennes, France, in 1996 and 2000, respectively. He joined the Electronic Engineering Department of the graduate engineering school IMT Altantiques, Brest, France, as a full-Time Associate Professor in 2001. He was a visiting professor in the Department of Electrical and Computer Engineering at McGill University, Montreal, Quebec, Canada, during 10 months (Sept. 2006 - June 2007). In 2009, C. Jego received Research Habilitation from Université of Bretagne Sud,

![](1-s2.0-S0743731525000735-main_assets/_page_12_Picture_9.jpeg)

Lorient, France. Then, he joined the graduate engineering school ENSEIRB-MATMECA, Bordeaux, France, as a full-time Professor in 2010. From 2013 to 2017, he was the Dean of the Electronics department of ENSEIRB-MATMECA Engineering School. From 2017 to 2022, he was the Dean of Studies of ENSEIRB-MATMECA Engineering School. Since 2022, he is the Dean of Research, Innovation and Technology Transfer of ENSEIRB-MATMECA Engineering School. C. Jego is also member the CSN research team (3 professors, 3 associate professors, 1 assistant professors, 15PhD students and 1 engineers) of the CNRS IMS laboratory, UMR 5218. His research activities are concerned with Algorithm-Architecture-Matching approach for FEC decoders in digital communications systems. His work is about all aspects of mapping algorithms to architectures to implementations. C. Jego is the author or coauthor of 40 peer-reviewed publications in international journals and 116 peer-reviewed articles in international conferences.

> **Camille Leroux** received his Ph.D. degree in Electronics Engineering from TELECOM Bretagne, Brest, France, in 2008. From 2008 to 2011 he worked as a Post Doctoral Research Associate in the Electrical and Computer Engineering Department at McGill University, Montreal, QC, Canada. He is an Associate Professor at Bordeaux INP since 2011. His research interests encompass algorithmic and architectural aspects of digital communication systems. More generally, he is interested in the hardware and software implementation of computationally intensive algorithms in a real-time environment.

![](1-s2.0-S0743731525000735-main_assets/_page_12_Picture_16.jpeg)

![](1-s2.0-S0743731525000735-main_assets/_page_12_Picture_17.jpeg)

## Areas requiring review

### Page 4: algorithm

![Original algorithm from page 4](1-s2.0-S0743731525000735-main_assets/_sami_review_page_4_1.png)

PDF text layer:

```text
Output: Boolean (TRUE if there is a solution, FALSE otherwise), achieved pe-
riod 𝑃𝑠𝑜𝑙 or 𝑃 +, used resources 𝑅𝑠𝑜𝑙, solution (𝗌,𝗋)
1: 𝑖 ← 0 ⊳ Current stage index
2: 𝑏 ← 0, 𝑒 ← 1 ⊳ Stage in [𝜏𝑏,𝜏𝑒[
3: while 𝑒 ≤ 𝑁 do ⊳ Loop to create packings
4: 𝑖 ← 𝑖 +1, 𝑏 ← 𝑒, 𝑒 ← 𝑏 +1
5: 𝑠𝑖 ← [𝜏𝑏,𝜏𝑏] ⊳ Adds tasks to 𝑠𝑖 while they fit
6: while 𝑒 ≤ 𝑁 and 𝑤([𝜏𝑏,𝜏𝑒], 1) ≤ 𝑃 + do
7: 𝑠𝑖 ← [𝜏𝑏,𝜏𝑒], 𝑒 ← 𝑒 +1
8: 𝑟𝑖 ← ⌈ 𝑤(𝑠𝑖,1)
𝑃 + ⌉ ⊳ Resources required for a packing
⊳ Has not fitted all tasks and 𝑠𝑖 is stateless
9: if 𝑒 ≤ 𝑁 and 𝑠𝑖 ∩ 𝐹 =∅ then
⊳ Tries to add other stateless tasks to 𝑠𝑖
10: 𝑓 ← 𝑒
11: while 𝑓 ≤ 𝑁 and 𝜏𝑓 ∈ 𝐿 do
12: 𝑠𝑖 ← [𝜏𝑏,𝜏𝑓 ], 𝑓 ← 𝑓 +1
13: 𝑟𝑖 ← ⌈ 𝑤(𝑠𝑖,1)
𝑃 + ⌉
14: if 𝑓>𝑁 then ⊳ No more successors
15: 𝑒 ← 𝑓
16: if 𝑒 ≠ 𝑓 then ⊳ 𝑠𝑖 is not the final stage, 𝜏𝑓 is stateful
17: 𝑠temp ← [𝜏𝑓 ,𝜏𝑓 ], 𝑒 ← 𝑓 ⊳ Successor stage
18: while 𝑤([𝜏𝑒−1,𝜏𝑓 ], 1) ≤ 𝑃 + do ⊳ Takes pred. tasks
19: 𝑠𝑖 ← [𝜏𝑏,𝜏𝑒−2], 𝑠temp ← [𝜏𝑒−1,𝜏𝑓 ], 𝑒 ← 𝑒 −1
20: if 𝑤(𝑠𝑖,𝑟𝑖 − 1) ≤ 𝑃 + then
21: 𝑟𝑖 ← 𝑟𝑖 −1
22: while 𝑤([𝜏𝑏,𝜏𝑒],𝑟𝑖) ≤ 𝑃 + do
23: 𝑠𝑖 ← [𝜏𝑏,𝜏𝑒], 𝑒 ← 𝑒 +1
24: else ⊳ No benefit leaving tasks to the successor
25: 𝑒 ← 𝑓, 𝑠𝑖 ← [𝜏𝑏,𝜏𝑒−1]
26: 𝑅𝑠𝑜𝑙 = ∑
𝑘=1,…,𝑖 𝑟𝑘 ⊳ Number of resources used
27: if 𝑅𝑠𝑜𝑙 ≤ 𝑅 then ⊳ Checks if the solution is valid
28: 𝑃𝑠𝑜𝑙 ← max𝑘=1,…,𝑖 𝑤(𝑠𝑘,𝑟𝑘)
29: Return (TRUE, 𝑃𝑠𝑜𝑙, 𝑅𝑠𝑜𝑙, (𝗌,𝗋))
30: else
31: Return (FALSE, 𝑃 +, 𝑅𝑠𝑜𝑙, (𝗌,𝗋))

```

Unverified OCR alternative:

| Algorithm                                                                                                                                          | PROOF(P)                                                              |
|----------------------------------------------------------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------|
| <b>Output:</b> Boolean (TRUE if there is a solution, FALSE otherwise), achieved per $P_{sol}$ or $P^+$ , used resources $R_{sol}$ , solution (s,r) |                                                                       |
| 1: $i \leftarrow 0$                                                                                                                                | $\triangleright$ <i>Current stage index</i>                           |
| 2: $b \leftarrow 0, e \leftarrow 1$                                                                                                                | $\triangleright$ <i>Stage in <math>[\tau_b, \tau_e]</math></i>        |
| 3: <b>while</b> $e \leq N$ <b>do</b>                                                                                                               | $\triangleright$ <i>Loop to create packing</i>                        |
| 4: $i \leftarrow i + 1, b \leftarrow e, e \leftarrow b + 1$                                                                                        |                                                                       |
| 5: $s_i \leftarrow [\tau_b, \tau_e]$                                                                                                               | $\triangleright$ <i>Adds tasks to <math>s_i</math> while they fit</i> |
| 6: <b>while</b> $e \leq N$ and $w([\tau_b, \tau_e], 1) \leq P^+$ <b>do</b>                                                                         |                                                                       |
| 7: $s_i \leftarrow [\tau_b, \tau_e], e \leftarrow e + 1$                                                                                           |                                                                       |
| 8: $r_i \leftarrow \lceil \frac{w(s_i, 1)}{p^+} \rceil$                                                                                            | $\triangleright$ <i>Resources required for a packing</i>              |
| $\triangleright$ <i>Has not fitted all tasks and <math>s_i</math> is stateless</i>                                                                 |                                                                       |
| 9: $i \leftarrow e \leq N$ and $s_i \cap \mathcal{T}_f = \emptyset$ <b>then</b>                                                                    |                                                                       |
| $\triangleright$ <i>Trys to add other stateless tasks to <math>s_i</math></i>                                                                      |                                                                       |
| 10: $f \leftarrow e$                                                                                                                               |                                                                       |
| 11: <b>while</b> $f \leq N$ and $\tau_f \in \mathcal{T}_f$ <b>do</b>                                                                               |                                                                       |
| 12: $s_i \leftarrow [\tau_b, \tau_f], f \leftarrow f + 1$                                                                                          |                                                                       |
| 13: $r_i \leftarrow \lceil \frac{w(s_i, 1)}{p^+} \rceil$                                                                                           |                                                                       |
| 14: <b>if</b> $f > N$ <b>then</b>                                                                                                                  | $\triangleright$ <i>No more successors</i>                            |
| 15: $e \leftarrow f$                                                                                                                               |                                                                       |
| 16: <b>if</b> $e \neq f$                                                                                                                           |                                                                       |

### Page 4: algorithm

![Original algorithm from page 4](1-s2.0-S0743731525000735-main_assets/_sami_review_page_4_2.png)

PDF text layer:

```text
Output: Minimal period 𝑃 , minimal used resources 𝑅′
1: 𝑃min ← 1
𝑅
∑
𝜏∈ 𝑤𝜏
2: 𝑃max ← 𝑃min + max𝜏∈ 𝑤𝜏
3: while 𝑃max − 𝑃min ≥ 1
𝑅 do
4: 𝑃mid ← 𝑃max +𝑃min
5: 𝑣𝑎𝑙𝑖𝑑, 𝑃𝑠𝑜𝑙, 𝑅𝑠𝑜𝑙, (𝗌,𝗋) ← PROBE(𝑃mid) ⊳ valid is TRUE if a solution was
found
6: if 𝑣𝑎𝑙𝑖𝑑 then
7: 𝑃 ← 𝑃𝑠𝑜𝑙 , 𝑅′ ← 𝑅𝑠𝑜𝑙
8: 𝑃max ← 𝑃𝑠𝑜𝑙 ⊳ 𝑃 can only get smaller
9: else
10: 𝑃min ← 𝑃𝑠𝑜𝑙 ⊳ 𝑃 can only get bigger
11: return 𝑃,𝑅′

```

Unverified OCR alternative:

| <b>Output:</b> Minimal period $P$ , minimal used resources $R'$                                                                                |
|------------------------------------------------------------------------------------------------------------------------------------------------|
| 1: $P_{\min} \leftarrow \frac{1}{R} \sum_{r \in T} w_r$                                                                                        |
| 2: $P_{\max} \leftarrow P_{\min} + \max_{r \in T} w_r$                                                                                         |
| 3: <b>while</b> $P_{\max} - P_{\min} \geq \frac{1}{R}$ <b>do</b>                                                                               |
| 4: $P_{\min} \leftarrow \frac{P_{\max} + P_{\min}}{2}$                                                                                         |
| 5: <i>valid</i> , $P_{sol}$ , $R_{sol}$ , (s,r) $\leftarrow$ PROBE( $P_{\min}$ ) $\triangleright$ <i>valid is TRUE if a solution was found</i> |
| 6: <b>if</b> <i>valid then</i>                                                                                                                 |
| 7: $P \leftarrow P_{sol}$ , $R' \leftarrow R_{sol}$                                                                                            |
| 8: $P_{\max} \leftarrow P_{sol}$ $\triangleright$ <i>P can only get smaller</i>                                                                |
| 9: <b>else</b>                                                                                                                                 |
| 10: $P_{\min} \leftarrow P_{sol}$ $\triangleright$ <i>P can only get bigger</i>                                                                |
| 11: <b>return</b> $P$ , $R'$                                                                                                                   |

### Page 11: algorithm

![Original algorithm from page 11](1-s2.0-S0743731525000735-main_assets/_sami_review_page_11_3.png)

PDF text layer:

```text
Output: Minimal period 𝑃 , minimal used resources 𝑅′
1: for 𝑖 ∈ [1,𝑁] , 𝑟 ∈ [0,𝑅] do ⊳ Initializes the solution matrix
2: Time[𝑖][𝑟] ← ∞ ⊳ Minimal maximum period
3: Interval[𝑖][𝑟] ← 0 ⊳ Number of tasks in the stage
4: Resources[𝑖][𝑟] ← ∞ ⊳ Number of resources used in the stage
5: for 𝑖 ∈ [1,𝑁] do ⊳ First solutions with intervals starting at 𝜏1
6: for 𝑟 ∈ [1,𝑅] do
7: 𝑟′ ← 𝑟 if [𝜏1,𝜏𝑖]∩ 𝐹 =∅ else 1 ⊳ Stateless stages can only use 1
resource
8: Time[𝑖][𝑟] ← 𝑤([𝜏1,𝜏𝑖],𝑟′
) ⊳ Weight with all tasks in the interval
9: Interval[𝑖][𝑟] ← 𝑖 ⊳ Stage includes 𝑖 tasks
10: Resources[𝑖][𝑟] ← 𝑟′ ⊳ and uses 𝑟′ resources
11: for 𝑖 ∈ [2,𝑁] do ⊳ Main loops
12: for 𝑟 ∈ [2,𝑅] do ⊳ 𝖯∗(𝑖, 𝑟)=
13: for 𝑗 ∈ [1,𝑖 − 1] do ⊳ min1≤𝑗<𝑖
14: for 𝑞 ∈ [1,𝑟 − 1] do ⊳ min0<𝑞<𝑟
15: 𝑟′ ← 𝑟 − 𝑞 if [𝜏𝑗,𝜏𝑖]∩ 𝐹 =∅ else 1 ⊳ Stateless stages can only
use 1 resource
16: 𝑡 ← max(Time[𝑗][𝑞],𝑤([𝜏𝑗+1,𝜏𝑖],𝑟′
17: if 𝑡< Time[𝑖][𝑟] or (𝑡 = Time[𝑖][𝑟] and 𝑟< Resources[𝑖][𝑟])
then
18: Time[𝑖][𝑟] ← 𝑡 ⊳ Best solution so far
19: Interval[𝑖][𝑟] ← 𝑖 − 𝑗
20: Resources[𝑖][𝑟] ← 𝑟′
21: 𝑃 ← Time[𝑁][1], 𝑅′ ← 1 ⊳ Finds the minimal period among solutions
22: for 𝑟 ∈ [2,𝑅] do
23: if Time[𝑁][𝑟] <𝑃 then
24: 𝑃 ← Time[𝑁][𝑟], 𝑅′ ← 𝑟
25: return 𝑃,𝑅′

```

Unverified OCR alternative:

| <b>Output: Minimal period <math>P</math>, minimal used resorces <math>R'</math></b>                 |                                                                                        |
|-----------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------------------|
| 1: <b>for</b> $i \in [1, N]$ , $r \in [0, R]$ <b>do</b>                                             | $\triangleright$ <i>Anticipates the solution matrix</i>                                |
| 2: $\text{Time}[i][r] \leftarrow \infty$                                                            | $\triangleright$ <i>Minimal maximum period</i>                                         |
| 3: $\text{Interval}[i][r] \leftarrow 0$                                                             | $\triangleright$ <i>Number of tasks in the stage</i>                                   |
| 4: $\text{Resources}[i][r] \leftarrow \infty$                                                       | $\triangleright$ <i>Number of resources used in the stage</i>                          |
| 5: <b>for</b> $i \in [1, N]$ <b>do</b>                                                              | $\triangleright$ <i>First solutions with intervals starting at <math>\tau_1</math></i> |
| 6: <b>for</b> $r \in [1, R]$ <b>do</b>                                                              |                                                                                        |
| 7: $r' \leftarrow r$ <b>if</b> $[\tau_1, \tau_1] \cap \mathcal{T}_F = \emptyset$ <b>else 1</b>      | $\triangleright$ <i>Stateless stages can only use 1</i>                                |
| <i>resource</i>                                                                                     |                                                                                        |
| 8: $\text{Time}[i][r] \leftarrow w([\tau_1, \tau_1], r')$                                           | $\triangleright$ <i>Weight with all tasks in the interval</i>                          |
| 9: $\text{Interval}[i][r] \leftarrow i$                                                             | $\triangleright$ <i>Stage includes i tasks</i>                                         |
| 10: $\text{Resources}[i][r] \leftarrow r'$                                                          | $\triangleright$ <i>and uses <math>r'</math> resources</i>                             |
| 11: <b>for</b> $i \in [2, N]$ <b>do</b>                                                             | $\triangleright$ <i>Main loops</i>                                                     |
| 12: <b>for</b> $r \in [2, R]$ <b>do</b>                                                             | $\triangleright$ $P^*(i, r) =$                                                         |
| 13: <b>for</b> $j \in [1, i - 1]$ <b>do</b>                                                         | $\triangleright$ $\min_{1 \leq j < i}$                                                 |
| 14: <b>for</b> $q \in [1, r - 1]$ <b>do</b>                                                         | $\triangleright$ $\min_{0 < q < r}$                                                    |
| 15: $r' \leftarrow r - q$ <b>if</b> $[\tau_j, \tau_j] \cap \mathcal{T}_F = \emptyset$ <b>else 1</b> | $\triangleright$ <i>Stateless stages can only</i>                                      |
| <i>use 1 resource</i>                                                                               |                                                                                        |
| 16: $t \leftarrow \max(\text{Time}[j][q], w([\tau_{j+$                                              |                                                                                        |

### Page 8: table

![Original table from page 8](1-s2.0-S0743731525000735-main_assets/_sami_review_page_8_4.png)

PDF text layer:

```text
( | 𝗌 | , 𝗋 ) Sim. 𝑇 𝑇𝑎𝑣𝑔 𝑇𝑚𝑒𝑑 𝑅 / 𝑅 ′
OTAC
((4,1,5,7,2), (1,1,1,14,1)) 47.17 43.86 43.95 18 / 18
RPTm
((1,1,1,1,1,1,1,1,2,8,1),
26.21 25.26 25.23 18 / 18
(1,1,1,1,1,1,1,1,1,8,1))
RBm
((1,2,1,1,1,1,1,2,8,1),
47.17 43.98 44.01 25 / 24
(1,1,1,1,1,1,1,1,15,1))
Nicol
((15,1,1,2), (1,1,1,1)) 6.66 6.58 6.58 4 / 4
Baseline
((1,3,1,3,3,2,5,1),
47.17 42.3 44.58 35 / 35
(1,1,1,1,1,1,28,1))
```
