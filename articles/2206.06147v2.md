# A DSEL for High Throughput and Low Latency Software-Defined Radio on Multicore CPUs

Adrien Cassagne∗, Romain Tajan†, Olivier Aumage‡, Camille Leroux†, Denis Barthou‡ and Christophe Jégo†

∗ Sorbonne Université, CNRS, LIP6, F-75005 Paris, France  
† IMS Laboratory, UMR CNRS 5218, Bordeaux INP, University of Bordeaux, Talence, France  
‡ Inria, Bordeaux Institute of Technology, LaBRI/CNRS, Bordeaux, France

arXiv:2206.06147v2 [cs.CL] 3 Aug 2022

**Abstract**—This article presents a new Domain Specific Embedded Language (DSEL) dedicated to Software-Defined Radio (SDR). From a set of carefully designed components, it enables to build efficient software digital communication systems, able to take advantage of the parallelism of modern processor architectures, in a straightforward and safe manner for the programmer. In particular, proposed DSEL enables the combination of pipelining and sequence duplication techniques to extract both temporal and spatial parallelism from digital communication systems. We leverage the DSEL capabilities on a real use case: a fully digital transceiver for the widely used DVB-S2 standard designed entirely in software. Through evaluation, we show how proposed software DVB-S2 transceiver is able to get the most from modern, high-end multicore CPU targets.

**Index Terms**—DSEL, SDR, Multicore CPUs, Pipeline, Real-time system, DVB-S2 transceiver

## I. Introduction

IGITAL communication systems are traditionally im-**D**plemented onto dedicated hardware (ASIC) to achieve high throughputs, low latencies and energy efficiency. However, hardware implementations suffer from a long time to market, are expensive and specific by nature [1], [2]. New communication standards such as the 5G are coming with large specifications and numerous possible configurations [3]. Connecting objects that exchange small amounts of data at low rates will live together with 4K video streaming for mobile phone games requiring high throughputs and low latencies [4].

To meet such diverse specifications, transceivers have to be able to adapt quickly to new configurations. Flexible, reconfigurable and programmable solutions are thus increasingly required, fueling a growing interest for the Software-Defined Radio (SDR). It consists in processing both the Physical (PHY) and Medium Access Control (MAC) layers in software [5], rather than in hardware. Shorter time to market, lower design costs, ability to be updated, to support and to interroperate with new protocols are its main advantages [6].

SDR can be implemented on various targets such as Field Programmable Gate Arrays (FPGAs) [7]–[12], Digital Signal Processors (DSPs) [10], [13], [14] or General Purpose Processors (GPPs) [15]–[18]. Many SDR elementary blocks have been optimized for Intel® and ARM® CPUs. High throughput results have been achieved on GPUs [19]–[23]; latency results are is still too high however to meet real time constraints and to compete with CPU implementations [22], [24]–[33]. This is mainly due to data transfers between the host (CPUs) and the device (GPUs), and to the nature of GPU designs, which are not optimized for latency efficiency. In this paper, we focus on the execution of SDR on multicore general purpose CPUs, similar to the equipment of antennas or transceivers.

Digital communication systems can be refined so that the transmitter and the receiver parts are decomposed into several processing blocks connected in a directed graph. This matches the dataflow model [34], [35]: Blocks are filters and links between blocks are data exchanges. Specific dataflow models such as the synchronous dataflow [36] and the cyclo-static dataflow [37], [38] allow the expression of a static schedule for the graph [39]. SDR however requires a parallel task graph between stateful tasks and a dynamic schedule due to early exits, conditionals and loop iterations. Maximizing throughput is the main objective, keeping latency as low as possible is a secondary objective. This constrains the time taken by data movements and requires optimizing for parallelism. For a SDR operating in antennas or transceivers, memory footprint is not an issue and all tasks run on multicore CPUs.

This paper includes the following contributions:

- A DSEL based on C++ to build parallel dataflow graphs for SDR signal processing, supporting loops, conditionals, pipeline and fork/join parallelism.

- A set of micro-benchmarks to analyze the time taken by the different constructs;

- A complete, real-life example using the DSEL, of a DVB-S2 transceiver running on both x86 and ARM CPUs.

Section II discusses related works. The proposed DSEL is presented in Section III. Section IV details scheduling and parallelism supports. Section V experiments with a DVB-S2 implementation built on the DSEL.

## II. Related Works

Many languages dedicated to streaming applications have been introduced [40]–[46]. These languages are often variants of the cyclo-static dataflow model and propose automatic parallelization techniques such as pipelining and forks/joins.

In [47], authors proposed a full compilation chain for SDR, based on LLVM on heterogeneous MPSoCs. This is promising but it differs from our approach. Indeed, we chose to integrate our language into C++, making the DSEL compatible with any C++11 compilers. Works are also tackling OS and hardware aspects of SDR [48]–[50]. However, the studied SDR systems are much simpler than those addressed in this paper.

Few solutions specifically target SDR sub-domain so far. GNU Radio [51] is the most famous one. It is open source and largely adopted by the community. It comes bundled with a large variety of digital communication techniques used in real life systems. The last version of GNU Radio (3.9) can take advantage of multi-core CPUs. One thread is spawn per block and the scheduling is directly managed by the operating system. While sufficient on uniform memory access (UMA) architectures [52], this does not take into account non uniform memory access (NUMA) architectures with many cores. A drawback of assigning a block per thread is that the designed SDR system is strongly linked to the parallelism strategy. Depending on the CPU architecture, it can be necessary to change the parallelism strategy while keeping the same SDR system description. GNU Radio designers are currently working on a proof of concept scheduler (newsched) for the future GNU Radio version 4 [53]. They introduced the concept of workers that can execute more than one block on a physical core. To the best of our knowledge, this new version of GNU Radio breaks the compatibility with the existing systems designed with GNU Radio and is not yet fully implemented. However, this new version goes in the same direction as what we propose and we hope that some contributions of this paper could help the GNU Radio project. To the best of our knowledge, GNU Radio does not implement the duplication mechanism presented in Section III-C and we show this is a key mechanism for high throughputs and scalability. Besides, a new construct in the next section (cf. the switcher module in Section III-A) allows the design loops and conditions for SDR systems, not yet supported by GNU Radio where only static directed acyclic graph can be managed.

Some other works are focusing particularly on an SDR implementation for a DVB-S2 transceiver. Hereafter are the projects we have identified:

- **leansdr**. A standalone open source project [54]. A low-density parity-check (LDPC) bit-flipping decoder [55] is chosen. The project does not support multi-threading.

- **gr-dvbs2rx**. An open source out-of-tree module [56] for GNU Radio. One of the motivation of this project is to increase the throughput compared to leansdr. The project is open-source and we were able to perform a fair comparison. The results are presented in Section V-E.

- **Grayver and Utter**. In a recently published paper [18], they succeed in building a 10 Gb/s DVB-S2 receiver on a cluster of server-class CPUs. The implementation is closed sources, making fair comparisons difficult.

## III. Description of the Proposed Domain Specific Embedded Language

This section introduces a DSEL working on *sets of symbols* (aka frames). It implements a form of the dataflow model, single rate, tailored to the relevant characteristics of digital communication chains with channel coding. The language defines *elementary* and *parallel* components.

### A. Elementary Components

Four elementary components are defined: *sequence*, *module*, *task* and *socket*. The *task* is the fundamental component. It can be an encoder, a decoder or a modulator for instance and is a single-threaded code function. It is designated as *filter* in the standard dataflow model. Though unlike a dataflow filter, a task can have an internal state and a private memory to store temporary data. Additionally, a set of tasks can share a common internal/private memory. In that case, multiple tasks are grouped into a single *module*. The main problem with internal memory is that tasks cannot be executed safely by several threads in parallel because of data races. However, in many cases the expression of a task or a set of tasks can be simplified by allowing stateful tasks and modules.

A task can consume and produce public data through the input and/or output *sockets* it exposes. Connecting the sockets of different tasks is called *binding*. An input socket can only be bound to one output socket, while an output socket can be bound to multiple input sockets. A task can only be executed once all its input sockets are bound.

Tasks can be grouped into a *sequence*. A sequence corresponds to a static schedule of tasks. To create a sequence, the designer specifies the first tasks and the last tasks to execute. Then the connected tasks are analyzed and a sequence object is built. The analysis is a depth-first traversal of the task graph and independent tasks are ordered according to the binding order of their inputs. The principle is to add a task to the array of function pointers when all the input sockets are visited in the depth first traversal of the tasks graph. After that, the output sockets of the current task are followed to reach new tasks. The order in which the tasks have been traversed is memorized in the sequence. When the designer calls the `exec` method on a sequence, the tasks are executed successively according to this statically scheduled order.

Fig. 1 shows two examples of task sequences. Fig. 1a is a simple chain of tasks. The designer only needs to specify its first task ($t_{1}$); the sequence analysis then follows the binding until the last task ($t_{4}$). In Fig. 1b, bound tasks exist before and after the current sequence, which also has two *first* tasks ($t_{1}$ and $t_{3}$) and two *last* tasks ($t_{5}$ and $t_{6}$). In this case, the designer has to explicitly specify that $t_{1}$ and $t_{3}$ are first tasks. If $t_{1}$ is sequentially defined before $t_{3}$ then $t_{1}$ will be executed first and $t_{3}$ after. The analysis starts from $t_{1}$ and continue to traverse new tasks if possible. In this example, $t_{2}$ can be executed directly after $t_{1}$, but $t_{4}$ cannot because it depends on $t_{3}$. So the analysis stops after $t_{2}$ and then restarts from $t_{3}$. Actually, the index $i$ of the $t_{i}$ task represents the execution order. The $t_{5}$ and $t_{6}$ last tasks have to be explicitly specified because their output sockets are bound: the analysis cannot guess the end of the sequence.

In targeted SDR applications, processing is continuously repeated on batches of frames as long as the system is on. A sequence is thus executed in a loop. When the last sequence task is executed, the next task is the first one on the next frame. The designer can control whether the sequence should restart by supplying a *condition function* to the sequence `exec` method. The boolean returned by the function conditions whether the sequence is repeated. A task of a sequence may also raise an abort exception upon some condition, to immediately stop the current sequence execution and start the first task of the sequence. In Fig. 1a if the $t_{3}$ task raises the abort exception then the next executed task is $t_{1}$.

Some digital communication systems include schemes that require a loop or a conditional. A sequence of tasks is executed one or more times depending on a *condition* task (or a *control* task). To build loops and conditionals, we introduce a switcher module composed of two control flow tasks. The *select* task selects one among several exclusive input paths. The *commute* task creates two or more exclusive output paths.

![Fig. 1](figs/fig01.png)

**Fig. 1.** Example of task sequences. (a) Simple chain sequence. (b) Sequence with multiple first and last tasks.

![Fig. 2](figs/fig02.png)

**Fig. 2.** Example of a sequence with a while loop. (a) Decomposition of the loop in modules. (b) Decomposition of the loop in sub-sequences. (c) Execution graph.

Fig. 2 illustrates a loop. To build a loop structure (a while loop in the example), the *select* and *commute* tasks (in the given order) of a common switcher module are used (see Fig. 2a). By convention, in a switcher module, the selected path is initialized to the highest possible path (here 1). So, at the first $t_{\mathrm{sel}}$ execution, the $t_{1}$ output will be selected. Then the $t_{2}$ control task will send 0 or 1 as a control socket to $t_{\mathrm{com}}$. Here the $t_{2}$ loop control task is based on the $t_{\mathrm{sel}}$ output socket. As a consequence, the path selection (0 or 1) is dynamic and depends on the runtime data. It is also possible to model the `for` loop behavior by ignoring the $t_{2}$ input data and by adding an internal state to $M_{2}$, namely the loop counter. If $t_{\mathrm{com}}$ receives a 0, then the internal path of the switcher will be 0. Then $t_{3}$, $t_{4}$ and $t_{5}$ tasks will be executed and $t_{\mathrm{sel}}$ will select the $t_{5}$ output instead of the $t_{1}$ output, and so on. Fig. 2b shows how the tasks are regrouped into sub-sequences. It enables to build the execution graph illustrated in Fig. 2c. The corresponding pseudo code of the presented loop is shown in Alg. 1. One can note that in the proposed DSEL there is no limitation to include nested loops schemes. The loop pattern is common in iterative demodulation/decoding. This is why it is required in a DSEL dedicated to SDR. As an exception rule in the graph construction, the *select* task is added to the graph when its last input socket is visited (while all the other tasks require all input sockets to be visited).

**Algorithm 1** Pseudo code of a loop (corresponding to Fig. 2)

&emsp;execute $SS_1$;  
&emsp;**while** execute $SS_2$ **and not** $t_2$.out:  
&emsp;&emsp;&emsp;execute $SS_3$;  
&emsp;execute $SS_4$;

Fig. 3 illustrates a `switch` structure. The same switcher module presented in while loop structures is necessary. The number of output/input sockets in resp. $t_{\mathrm{com}}$/$t_{\mathrm{sel}}$ tasks is 3 instead of 2 in the while loop example. Also, the position of these tasks has been swapped, in the current example $t_{\mathrm{com}}$ is executed before $t_{\mathrm{sel}}$. $t_{2}$ is a control task that depends on the output of $t_{1}$. The $t_{2}$ task output can be 0, 1 or 2. The switch exclusive path is determined dynamically depending on the runtime data. Fig. 3a shows the decomposition of the tasks in sub-sequences and Fig. 3b presents the resulting execution graph. Alg. 2 gives the corresponding pseudo code. The switch pattern is useful in many SDR contexts. For instance, depending on the signal to noise ratio (SNR), the receiver can select a different path adapted to the signal quality.

![Fig. 3](figs/fig03.png)

**Fig. 3.** Example of a sequence with a switch. (a) Decomposition of the switch in sub-sequences. (b) Execution graph.

**Algorithm 2** Pseudo code of a switch (corresponding to Fig. 3)

&emsp;execute $SS_1$;  
&emsp;**switch** $t_2$.out:  
&emsp;&emsp;&emsp;**case** 0: execute $SS_2$;  
&emsp;&emsp;&emsp;**case** 1: execute $SS_3$;  
&emsp;&emsp;&emsp;**case** 2: execute $SS_4$;  
&emsp;execute $SS_5$;

### B. Performance Evaluation on Micro-benchmarks

In this section, an estimation of the DSEL overhead is measured from four micro-benchmarks: a simple chain (see Fig. 1a) denoted $MB_{1}$, a single `for` loop (Fig. 2) denoted $MB_{2}$, a system of two nested `for` loops denoted $MB_{3}$, and a system with a `switch` (Fig. 3) denoted $MB_{4}$. In $MB_{1}$, $MB_{2}$ and $MB_{3}$ three computational tasks are chained. In $MB_{2}$, the loop performs 10 iterations. In $MB_{3}$, the inner loop performs 5 iterations, the outer loop performs 2 iterations. In $MB_{4}$, three computational tasks are chained in the first path, two in the second path and a single in the last path. Moreover, an iterate task is configured to perform a cyclic path selection (0,1,2,0,1,2,...). In each computational task, an active wait of the same amount of time is performed. Four types of tasks are used: *computational* tasks $\mathcal{C}$, *select* and *commute* switcher module tasks $\mathcal{S}_{\mathrm{sel}}$ and $\mathcal{S}_{\mathrm{com}}$ resp., and *iterate* tasks $\mathcal{I}$ to determine paths in loops and switches ($\mathcal{I}$ = control task).

Evaluations ran on a single core of an Intel® Core™ i5-8250U @ 1.60 GHz. The *Turbo Boost* mode has been disabled. This processor has a 15-Watt TDP that matches embedded system constraints. Though duration of a $\mathcal{C}$ task is controlled by the programmer, we measured a constant 135 ns overhead due to the DSEL and to the system call behind the `std::chrono::steady_clock::now()` function. We measured $\mathcal{S}_{\mathrm{sel}}$ tasks around 60 ns, $\mathcal{S}_{\mathrm{com}}$ tasks around 80 ns, and $\mathcal{I}$ tasks around 70 ns. Later on, $\mathcal{S}_{\mathrm{sel}}$, $\mathcal{S}_{\mathrm{com}}$ and $\mathcal{I}$ tasks are reported as overhead. both $\mathcal{S}_{\mathrm{sel}}$ and $\mathcal{S}_{\mathrm{com}}$ tasks are copy-less, thus for a given configuration, their execution time is constant.

Tab. I reports the execution time of 1 125 000 $\mathcal{C}$ tasks for each case. Column *Seq. exec.* gives the number of sequence executions required to run 1 125 000 $\mathcal{C}$ tasks. Theoretical time is computed directly from the number of $\mathcal{C}$ tasks and the duration of the active waiting in each task: $\mathcal{T}_{\mathrm{theoretical}} = 1125000 \times 4 \mu$s $= 4500$ ms. *Run time* column reports the measured execution time. Remaining columns report task counts and overheads per task types. Last column *Other* reports the residual time that does not come from the tasks execution. In each benchmark, a stop condition is evaluated at the end of the sequence. The condition checks that the current number of executions is lower than the one given in the *Seq. exec.* column. This comes with an extra cost because of an additional function call for each sequence execution. This is also why the execution time of $MB_{4}$ is higher than $MB_{3}$, there is significantly more sequence executions in $MB_{4}$.

**Table I.** Execution of 1 125 000 $\mathcal{C}$ tasks of 4 µs each. Theoretical execution time is 4500 ms for each micro-benchmark. Columns from "$\mathcal{C}$ tasks" to "Other" are the overhead.

| Label | Seq. exec. | Run time (ms) | $\mathcal{C}$ Exec. | $\mathcal{C}$ Time (ms) | $\mathcal{S}_\mathrm{sel}$ Exec. | $\mathcal{S}_\mathrm{sel}$ Time (ms) | $\mathcal{S}_\mathrm{com}$ Exec. | $\mathcal{S}_\mathrm{com}$ Time (ms) | $\mathcal{I}$ Exec. | $\mathcal{I}$ Time (ms) | Other Time (ms) |
|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| $MB_1$ | 375000 | 4656.45 | 1125000 | 151.86 | – | – | – | – | – | – | 4.59 |
| $MB_2$ | 37500 | 4744.08 | 1125000 | 151.86 | 412500 | 24.75 | 412500 | 33.00 | 412500 | 28.88 | 5.59 |
| $MB_3$ | 37500 | 4777.03 | 1125000 | 151.86 | 562500 | 33.75 | 562500 | 45.00 | 562500 | 39.38 | 7.04 |
| $MB_4$ | 562500 | 4784.88 | 1125000 | 151.86 | 562500 | 33.75 | 562500 | 45.00 | 562500 | 39.38 | 14.89 |

Fig. 4 shows the overhead depending on the granularity of the $\mathcal{C}$ tasks. It results that from 4 $\mu$s tasks, the proposed DSEL has an acceptable overhead. For tasks longer than 4 $\mu$s the overhead is negligible. This shows that the proposed DSEL matches the low latency requirements of SDR systems.

![Fig. 4](figs/fig04.png)

**Fig. 4.** Global overhead of the proposed DSEL on 4 micro-benchmarks.

### C. Parallel Components

A sequence can be duplicated, to let several threads execute it in parallel, see Fig. 5. The number $t$ of duplicates is a parameter of its constructor. There is no synchronization between sequence duplicates. Each threaded sequence can be executed on one dedicated core and the public data transfers remain on this core for the data reuse in the caches. By default, modules have no duplication mechanism (see next section).

In some particular cases such as in the signal synchronization processing, the tasks can have a dependency on themselves. It is then impossible to duplicate the sequence because of the sequential nature of the tasks. To overcome this issue, the well-known pipelining strategy can be applied to increase the sequence throughput up to the slowest task throughput. The proposed DSEL comes with a specific *pipeline* component to this purpose. The pipeline takes multiple sequences as input. Each sequence of the pipeline is called a *stage*, run on one thread. For instance, a 4-stage pipeline creates 4 threads. A pipeline stage can be combined with the sequence duplication strategy. It means that there are nested threads in the current stage thread. Pipelining comes with an extra synchronization cost between the stage threads, implementation details are discussed in the next section.

![Fig. 5](figs/fig05.png)

**Fig. 5.** Sequence duplication for multi-threaded execution. The modules are duplicated with their tasks and data.

## IV. Automated Parallelization Techniques

### A. Sequence Duplication

In a fully dataflow-compliant model, there is no need to duplicate the sequence because a stateless task is always thread-safe. In the proposed DSEL with stateful tasks, a *clone* method is defined for each module to deal with internal state and private memory (stored in the module). The *clone* method is polymorphic and defined in the *Module* abstract class. It relies on the implicit copy constructors and a *deep copy* protected method (overridable). It is the responsibility of the *ModuleImpl* developer to correctly override the *deep copy* method and to make sure the duplication is valid for this module. The *deep copy* method deals with pointer and reference members. If the pointer/reference members are read-only (`const`), then the implicit copy constructor copies the memory addresses automatically. When the current *ModuleImpl* class owns one ore more writable references, the module cannot be cloned and its tasks are sequential. However, for a writable pointer member, the developer can explicitly allocate a new pointer in the *deep copy* method.

### B. Pipeline

In this section, the pipeline implementation is illustrated through a simple example. Fig. 6 shows the difference between a pipeline description (see Fig. 6a) and its actual instantiation (see Fig. 6b). In Fig. 6 we suppose that the $t_{1}$, $t_{4}$ and $t_{5}$ tasks cannot be duplicated (plain boxes). The designer knows that the execution time of the $t_{1}$ task is higher than the cumulated execution time of tasks $t_{4}$ and $t_{5}$. We assume that the cumulated execution time of $t_{2}$ and $t_{3}$ is approximatively four times higher than $t_{1}$. This knowledge motivates the splitting of the stages 1, 2 and 3. There is no need to split the $t_{4}$ and $t_{5}$ tasks in two stages because the overall throughput is limited by the slowest stage ($t_{1}$ here). Stage 2 is duplicated four times to increase its throughput by four as we know that its latency is approximatively four times that of Stage 1. In general, a preliminary profiling phase of the sequential code is required to guide the pipeline strategy. Listing 7 presents the C++ DSEL source code corresponding to the pipeline description in Fig. 6a. Each task $t_{i}$ is contained (as a method) in the $M_{i}$ module (or class). The four main steps are: 1) Creation of the modules; 2) Binding of the tasks; 3) Creation of the pipeline strategy; 4) Pipeline execution.

Fig. 6b presents the internal structure of the pipeline. As we can see, new tasks have been automatically added: $push_{1\rightarrow n}$, $pull_{1\rightarrow n}$ shared by a *1 to n adaptor* module and $push_{n\rightarrow1}$, $pull_{n\rightarrow1}$ shared by a *n to 1 adaptor* module. The binding as been modified to insert the tasks of the adaptors. In the initial pipeline description, $t_{1}$ is bound to $t_{2}$. In a parallel pipelined execution this is not possible anymore because many threads are running concurrently: One for stage 1, four for stage 2 and one for stage 3 in the example. To this purpose, the adaptors implement a producer-consumer scheme. The yellow diamonds represent the buffers that are required. The $push_{1\rightarrow n}$ and $pull_{n\rightarrow1}$ tasks can only be executed by a single thread while the $pull_{1\rightarrow n}$ and $push_{n\rightarrow1}$ tasks are thread-safe. The $push_{1\rightarrow n}$ task copies its input socket in one buffer each time it is called. There is one buffer per duplicated sequence. To guarantee that the order of the input frames is preserved, a round-robin scheduling has been adopted. On the other side, the $pull_{n\rightarrow1}$ task is copying the data from the buffers to its output socket, with the same round-robin scheduling.

The size of the synchronization buffers in the adaptors are defined on creation. The default size is one. During the copy of the input socket data in one of the buffers, threads cannot access the data until the copy is finished. The synchronization is automatically managed by the framework. If the buffer is full, the producer ($push_{1\rightarrow n}$ and $push_{n\rightarrow1}$ tasks) has to wait. The same applies for the consumer ($pull_{1\rightarrow n}$ and $pull_{n\rightarrow1}$ tasks) if the buffer is empty. We implemented both active and passive waiting.

Copies from and to buffers are expensive. These copies are removed by dynamically re-binding the tasks just before and just after the *push* and *pull* tasks, and casting the tasks into copyless variants. It is also necessary to bypass the regular execution in the $push_{1\rightarrow n}$, $pull_{1\rightarrow n}$, $push_{n\rightarrow1}$ and $pull_{n\rightarrow1}$ tasks. This replaces the source code of the data buffer copy by a simple pointer copy. The pointers are exchanged cyclically.

In Fig. 6b, the pipeline threads are pinned to specific CPU cores. This is the direct consequence of the lines 31-35 in Listing 7. The *hwloc* library [57] has been used and integrated in our DSEL to pin the software threads to processing units (hardware threads). In the given example, we assume that the CPU cores can only execute one hardware thread (SMT off). The threads pinning is given by the designer. This can improve the multi-threading performance on NUMA architectures.

Fig. 6 is an example of a simple chain of tasks. More complicated task graphs can have more than two tasks to synchronize between two pipeline stages. The adaptor implementation can manage multiple socket synchronizations. The key idea is to deal with a 2-dimensional array of buffers. Another difficult case is when a task $t_{1}$ is in stage 1 and possesses an output socket bound to an other task $t_{x}$ which is located in the stage 4. To work, the pipeline adaptors between the stages 1 and 2 and the stages 2 and 3 automatically synchronize the data of the $t_{1}$ output socket.

![Fig. 6](figs/fig06.png)

**Fig. 6.** Example of a pipeline description and the associate transformation with adaptors. (a) Description of a pipeline: tasks creation, tasks binding and sequences/stages definition (with the corresponding number of threads). (b) Automatic parallelization of a pipeline description: sequence duplications, 1 to $n$ and $n$ to 1 adaptors creation and binding.

```cpp
         m1_obj(/* ... */); // 'M1' class & 't1' task
         m2_obj(/* ... */); // 'M2' class & 't2' task
     . . .
         m5_obj(/* ... */); // 'M5' class & 't5' task

 2) binding of the tasks
                  = m1_obj[sck::t1::out];
                  = m2_obj[sck::t2::out];
     . . .
                  = m4_obj[sck::t4::out];

 3) creation of the pipeline (= sequences and pipeline
    analyses)
              pipeline(
// first task of the sequence (for validation purpose)
m1_obj[tsk::t1],
// description of the sequence decomposition in
// 3 pipeline stages
{
  { { m1_obj[tsk::t1] },   // first tasks of stage 1
    { m1_obj[tsk::t1] } }, // last  tasks of stage 1
  { { m2_obj[tsk::t2] },   // first tasks of stage 2
    { m3_obj[tsk::t3] } }, // last  tasks of stage 2
  { { m4_obj[tsk::t4] },   // first tasks of stage 3
    { m5_obj[tsk::t5] } }, // last  tasks of stage 3
},
// number of threads per stage (4 sequence duplications
// in stage 2)
{ 1,4,1 }, /* ... */
// explicit pinning of the threads
{
  {       1 }, // stage 1: thread  '1'   to core  '1'
  { 3,4,5,6 }, // stage 2: threads '1-4' to cores '3-6'
  {       8 }, // stage 3: thread  '1'   to core  '8'


 4) execution of the pipeline, it is indefinitely
    executed in loop
                 { return false; });
```

**Fig. 7.** C++ DSEL source code of the pipeline described in Fig. 6.

## V. Application on the DVB-S2 Standard

In this section, we present a real use case of our DSEL. The second generation of Digital Video Broadcasting standard for Satellite (DVB-S2) [58] is a flexible standard designed for broadcast applications. DVB-S2 is typically used for the digital television (HDTV with H.264 source coding). The full DVB-S2 transmitter and receiver are implemented in a SDR-compliant system. Two Universal Software Radio Peripherals (USRPs) N320<sup>1</sup> have been used for the analog signal transmission and reception where all the digital processing of the system have been implemented. The purpose of this section is not to detail all the implemented tasks extensively, but rather to expose the system as a whole. Some specific focuses are given to describe the main encountered problems and solutions.

### A. Transmitter Software Implementation

The DVB-S2 coding scheme rests upon the serial concatenation of a Bose, Ray-Chaudhuri & Hocquenghem (BCH) and a LDPC code. The selected modulation is a Phase-Shift Keying (PSK). The standard defines 32 MODulation and CODing schemes or *MODCODs*. This work focuses on the 3 MODCODs given in Tab. II. Depending on the MODCOD, the PSK modulation and the LDPC code rate $R$ vary. In MODCOD 1 and 2 there is no interleaver, MODCOD 3 uses a column/row interleaver. $K_{\mathrm{BCH}}$ or $K$ is the number of information bits and the input size of the BCH encoder. $N_{\mathrm{BCH}}$ or $K_{\mathrm{LDPC}}$ is the output size of the BCH encoder and the input size of the LDPC encoder. For each selected MODCOD, $N_{\mathrm{LDPC}} = 16200$. With the pay load header (PLH) and pilots bits, the frame size ($N_{\mathrm{PLH}}$ or $N$) contains a total of 16740 bits.

Fig. 8 shows the DVB-S2 transmitter decomposition in tasks and pipeline stages. Intrinsically sequential tasks are represented by plain boxes. The DVB-S2 transmitter has been implemented in software with the proposed DSEL. Out of conciseness, it is not detailed in this paper as it is much more simpler than the receiver part of the system in terms of computational requirement and complexity of the tasks graph.

**Table II.** Selected DVB-S2 configurations (MODCOD).

| Config. | Mod. | Rate $R$ | $K_\mathrm{BCH}$ | $K_\mathrm{LDPC}$ | Interleaver |
|---|:-:|:-:|--:|--:|:-:|
| MODCOD 1 | QPSK | 3/5 | 9552 | 9720 | no |
| MODCOD 2 | QPSK | 8/9 | 14232 | 14400 | no |
| MODCOD 3 | 8-PSK | 8/9 | 14232 | 14400 | col/row |

![Fig. 8](figs/fig08.png)

**Fig. 8.** DVB-S2 transmitter software implementation.

### B. Receiver Software Implementation

Fig. 9 presents the task decomposition of the DVB-S2 receiver software implementation with the five distinct phases. The plain tasks are intrinsically sequential and cannot be duplicated. The first phase is called the *waiting phase* (see Fig. 9a). It consists in waiting until a transmitter starts to transmit. The *Synchronizer Frame* task ($t^{\mathrm{Rx}}_{8}$) possesses a frame detection criterion. When a signal is detected, the *learning phase 1* (see Fig. 9a) is executed during 150 frames. After that the *learning phase 2* (see Fig. 9a) is also executed during 150 frames. After the *learning phase 1 and 2*, the tasks have to be re-bound for the *learning phase 3* (see Fig. 9b). This last learning phase is applied over 200 frames. After the 500 frames of these successive learning phases, the final *transmission phase* is established (see Fig. 9b).

In a real life communication systems, the internal clocks of the radios can drift slightly. A specific processing has to be added in order to be resilient. This is achieved by the *Synchronizer Timing* tasks ($t^{\mathrm{Rx}}_{5}$ and $t^{\mathrm{Rx}}_{6}$). Similarly, the radio transmitter frequency does not perfectly match the receiver frequency, so the *Synchronizer Frequency* tasks ($t^{\mathrm{Rx}}_{3}$ , $t^{\mathrm{Rx}}_{10}$ and $t^{\mathrm{Rx}}_{11}$) recalibrate the signal to recover the transmitted symbols. Finally LDPC decoder is a block coding scheme that requires to know precisely the first and last bits of the codeword. The *Synchronizer Frame* task ($t^{\mathrm{Rx}}_{8}$) uses the PLH and pilots bits inserted by the transmitter to recover the first and last symbols. The *Synchronizer Timing* module is composed by two separated tasks (*synchronize* or $t^{\mathrm{Rx}}_{5}$ and *extract* or $t^{\mathrm{Rx}}_{6}$). This behavior is different from the other *Synchronizer* modules. The *synchronize* task ($t^{\mathrm{Rx}}_{5}$ or $t^{\mathrm{Rx}}_{3,4,5}$) has two output sockets, one for the regular data and another one for a mask. The regular data and the mask are then used by the *extract* task ($t^{\mathrm{Rx}}_{5}$) to screen which data is selected for the next task. The *Synchronizer Timing* tasks ($t^{\mathrm{Rx}}_{5}$ and $t^{\mathrm{Rx}}_{6}$) have a high latency compared to the others tasks, thus splitting the treatment in two tasks is a way to increase the throughput of the pipeline.

Besides in some cases the task does not have enough samples to produce a frame. In such cases, the *extract* task raises an abort exception. The exception is caught and the sequence restarts from the first task ($t^{\mathrm{Rx}}_{1}$).

During the waiting and learning phases 1 and 2, the *Synchronizer Freq. Coarse*, the *Filter Matched* and a part of the *Synchronizer Timing* have to work symbol by symbol. They have been grouped in the *Synchronizer Pilot Feedback* task ($t^{\mathrm{Rx}}_{3,4,5}$). $t^{\mathrm{Rx}}_{3,4,5}$ also requires a feedback input from the *Synchronizer Frame* task ($t^{\mathrm{Rx}}_{8}$). This behavior is no longer necessary in subsequent phases, so the $t^{\mathrm{Rx}}_{3,4,5}$ task has been split in $t^{\mathrm{Rx}}_{3}$ , $t^{\mathrm{Rx}}_{4}$ and $t^{\mathrm{Rx}}_{5}$ . Consequently, the feedback from the $t^{\mathrm{Rx}}_{8}$ second output socket is left unbound.

Fig. 10 shows the frame error rate (FER) decoding performance results of the 3 selected MODCODs. The shapes represent the channel conditions: Squares stand for a standard simulated additive white Gaussian noise (AWGN) channel, triangles are a simulated AWGN channel in which frequency shift, phase shift and symbol delay have been taken into account, circles are the real conditions measured performances with the USRPs. There is a 0.2 dB inaccuracy in the noise estimated by the $t^{\mathrm{Rx}}_{13}$ task. It is symbolized by the extra horizontal bars over the circles. The MODCOD 1 is represented by dashed lines, MODCOD 2 by dotted lines and MODCOD 3 by solid lines. For each MODCOD, the LDPC decoder is based on the belief propagation algorithm with horizontal layered scheduling (10 iterations) and with the min-sum node update rules. Each DVB-S2 configuration has a well-separated SNR predilection zone.

![Fig. 9](figs/fig09.png)

**Fig. 9.** DVB-S2 receiver software implementation. (a) Waiting phase and learning phase 1 & 2. (b) Learning phase 3 & transmission phase.

![Fig. 10](figs/fig10.png)

**Fig. 10.** DVB-S2 frame error rate (FER) decoding performance (LDPC BP h-layered, min-sum, 10 ite.).

### C. Open Source Integration with AFF3CT Toolbox

The proposed software implementation of the DVB-S2 digital transceiver is open source<sup>2</sup>. It is described with the help of the AFF3CT toolbox [59]. AFF3CT is a library dedicated to the digital communication systems and more specifically to the channel decoding algorithms. In this paper, we extend AFF3CT with the presented DSEL to the SDR use case while keeping the interoperability, reproducibility and maintainability philosophy initiated in the toolbox. Some components are directly used from the AFF3CT library (black dashed-dotted tasks in Fig. 8 and Fig. 9b) and are optimized for efficiency. For instance, knowing that the LDPC decoding is one of the most compute intensive task, an existing high performance SIMD implementation is used, based on the portable MIPP library [60]. Additional AFF3CT tasks have been implemented specifically for this project (blue boxes in Fig. 8, 9a and 9b). These new tasks mainly address two areas: signal synchronizations and filters, and real-time communications.

### D. Evaluation

This section evaluates the receiver part of the system. The transmitter part as it is not the most compute intensive part and high throughputs are much more easier to reach. All the presented results have been obtained on two high-end NUMA machines. One is composed by two Intel® Xeon™ Platinum 2.70 Ghz 8168 CPUs, 24 cores 128GB RAM (denoted as x86). *Turbo Boost* mode has been disabled for the reproducibility of the experiment results. Each core is powered by AVX-512F SIMD ISA. The second architecture is composed by two Cavium ThunderX2® 2.00 GHz CN9975 v2.1 CPUs, 28 cores, 256 GB of RAM (denoted as ARM). Each core is powered by NEON SIMD ISA. In the proposed implementation, the data are represented by 32-bit floating-point numbers. Data parallelism level is thus 16 for AVX-512F ISA and 4 for NEON ISA. For both targets, the GNU C++ compiler version 9.3 has been used with the following flags: `-O3 -march=native`.

An high performance LDPC decoder implementation with the inter-frame SIMD technique is used (the early termination criterion has been switched on). This choice has the effect of computing sixteen/four frames at once in each task of the receiver (depending on the x86 or ARM target). It negatively affects the overall latency of the system (by a factor of sixteen/four). But it is not important in the video streaming targeted application. The *Decoder LDPC* task ($t^{\mathrm{Rx}}_{16}$) is the only one in the receiver to take advantage of the inter-frame SIMD technique. The other tasks simply process sixteen/four frames sequentially.

Tab. III presents the tasks throughputs and latencies measured for a sequential execution of the MODCOD 2 in the transmission phase (x86 target). The tasks have been regrouped per stage in order to introduce the future decomposition when the parallelism is applied. The throughputs have been normalized to the number of information bits ($K = 14232$). This enables the comparison among all the reported throughputs.

The stage 7 takes 76% of the time with especially the *Decoder BCH* task ($t^{\mathrm{Rx}}_{17}$) that takes 59% of the time. $t^{\mathrm{Rx}}_{17}$ should not take so many time compared to the other tasks. However, we chose to not spend too much time in optimizing the BCH decoding process as the stage 7 throughput can easily be increased with the sequence duplication technique. The second slower stage in the stage 3. This stage is the main hotspot of the implemented receiver. The stage 3 contains only one synchronization task ($t^{\mathrm{Rx}}_{5}$). In the current implementation this task cannot be duplicated (or parallelized) because there is an internal data dependency with the previous frame (state-full task). The stage 3 is the real limiting factor of the receiver. If a machine with an infinite number of cores is considered, the maximum reachable information throughput is 55.42 Mb/s.

We did not try to parallelize the waiting and the learning phases. We measured that the whole learning phase (1, 2 and 3) takes about one second. During the learning phase, the receiver is not fast enough to process the received samples in real time. To fix this problem, the samples are buffered in the *Radio - receive* task ($t^{\mathrm{Rx}}_{1}$). Once the learning phase is done, the transmission phase is parallelized. Thus, the receiver becomes fast enough to absorb the radio buffer and samples in real time. During the transmission phase, the receiver is split into 8 stages as presented in Fig. 9b. This decomposition has been motivated by the nature of the tasks (sequential or parallel) and by the sequential measured throughput. The number of stages has been minimized in order to limit the pipeline overhead. Consequently, sequential and parallel tasks have been regrouped in common stages. The slowest sequential task ($t^{\mathrm{Rx}}_{5}$) has been isolated in the dedicated stage 3. The other sequential stages have been formed to always have a higher throughput than the stage 3. The sequential throughput of the stage 7 (5.35 Mb/s) is lower than the throughput of the stage 3 (55.42 Mb/s). This is why the sequence duplication has been applied. The stage 7 has been parallelized over 28 threads. This looks overkill but the machine was dedicated to the DVB-S2 receiver and the throughput of the *Decoder LDPC* task ($t^{\mathrm{Rx}}_{16}$) varies depending on the SNR. An early termination criterion was enabled. When the signal quality is very good, the *Decoder LDPC* task runs fast and the threads can spend a lot of time in waiting. With the passive waiting version of the adaptor *push* and *pull* tasks, the CPU dynamically adapt the cores charge and energy can be saved. In Tab. III, the presented *Decoder LDPC* task throughputs and latencies are optimistic because we are in a SNR error-free zone. All the threads are pinned to a single core with the *hwloc* library. The 28 threads of the stage 7 are pinned in round-robin between the CPU sockets. By this way, the memory bandwidth is maximized thanks to the two NUMA memory banks. The strategy of the stage 7 parallelism is to maximize the throughput. During the duplication process (modules clones), the thread pinning is known and the memory is copied into the right memory bank (first touch policy). All the other pipeline stages (1, 2, 3, 4, 5, 6 and 8) are running on a single thread. Because of the synchronizations between the pipeline stages (adaptor pushes and pulls), the threads have been pinned on the same socket. The idea is to minimize the pipeline stage latencies in maximizing the CPU cache performance. It avoids the extra-cost of moving the cache data between the sockets. On the ARM target, the pipeline has been decomposed in 12 sequential stages and 1 parallel stage of 40 threads (stage 7).

The receiver program needs around 1.3 GB of the global memory when running in sequential while it needs around 30 GB in parallel. The memory usage increases because of the sequence duplications in the stage 7. The duplication operation takes about 20 seconds. It is made at the very beginning of the program (before the waiting phase). It is worth mentioning that the amount of memory was not a critical resource. So, we did not try to reduce its overall occupancy.

Fig. 11 presents the repartition of the time in the pipeline stages on the x86 target (MODCOD 2). The receiver is running over 35 threads. Fig. 11a shows the pipeline implementation with data copies. Fig. 11b shows the pipeline implementation with pointer copies (copy-less). *Push wait* and *Pull wait* are the percentage of time spent in passive or active waiting. *Push copy* and *Pull copy* are the percentage of time spent in copying the data to and from the adaptors buffers. *Standard tasks* is the cumulative percentage of time spent by the tasks presented in Fig. 9b. In both implementations the pipeline stage throughput is constraint by the slowest one. In Fig. 11a the measured throughput per stage is 40 Mb/s whereas in Fig. 11b the measured throughput is 55 Mb/s. The copy-less implementation throughput is $\approx$ 27% higher than the data copy implementation. Fig. 11a shows that the copy overhead is non-negligible. A 27% slowdown is directly due to these copies in the stage 3. It largely justifies the copy-less implementation. In Fig. 11b and in the stage 3, 100% of time is taken by the $t^{\mathrm{Rx}}_{5}$ task. This is also confirmed by the measured throughput (55 Mb/s) which is very close the sequential throughput (55.42 Mb/s) reported in Tab. III.

Tab. IV summarizes sequential and parallel throughputs for the 3 MODCODs presented in Tab. II. To measure the maximum achievable throughput, the USRP modules are removed and samples are read from a binary file. This is because the pipeline stages are naturally adapting to the slowest one. It means that in a real communication, the throughput of the radio is always configured to be just a little bit slower than the slowest stage. Otherwise the radio task has to indefinitely buffer samples even though the amount of available memory in the machine is not infinite. The information throughput ($K$ bits) is the final useful throughput for the user. Between the MODCOD 1 and 2, only the LDPC code rate varies ($R = 3/5$ and $R = 8/9$ resp.). In the parallel implementation, it has a direct impact on the information throughput. Between the MODCOD 2 and 3, the modulation varies (QPSK and 8-PSK resp.) and the frames have to be deinterleaved (column/row interleaver). High order modulation reduces the amount of samples processed in the *Synchronizer Timing* task ($t^{\mathrm{Rx}}_{5}$): this results in higher throughput (80 Mb/s for the 8-PSK) in the slowest stage 3. In the parallel implementation, the pipeline stage throughputs are adapting to the slowest stage 3. It results in an important speedup. In the sequential implementation, it results in a little slowdown. Indeed, the additional time spent in the *deinterleave* task ($t^{\mathrm{Rx}}_{15}$) is higher than the time saved in the *Synchronizer Timing* task ($t^{\mathrm{Rx}}_{5}$).

These results demonstrate the benefit of our parallel implementation. Throughput speedups range from 10 to 20 compared to the sequential implementation. Selected configurations each are most efficient in different SNR zones (as shown in Fig. 10), depending on the signal quality. For instance, MODCOD 1 is adapted for noisy environments (3 dB). However the information throughput is limited to 37 Mb/s (x86 target). MODCOD 3 is more adapted to clearer signal conditions (7.5 dB) and the information throughput reaches 80 Mb/s (x86 target). MODCOD 2 is in-between. The throughputs obtained on the ARM target are lower than on the x86 CPUs (by a factor of $\approx$ 2 when running in parallel). It can be explained by the limited mono-core performance of the ThunderX2 architecture: the frequency is lower (2.0 GHz versus 2.7 GHz) and the SIMD width is smaller (128-bit in NEON versus 512-bit in AVX-512F). However, being able to run the transceiver on both x86 and ARM CPUs with comparable throughput demonstrates the flexibility and the portability of the proposed framework.

**Table III.** Tasks sequential throughputs and latencies of the DVB-S2 receiver (transmission phase, 16288 frames, inter-frame level = 16, MODCOD 2, error-free SNR zone, x86 target). Sequential tasks are represented by blue rows (🟦). The slowest seq. stage is in red (🟥) while the slowest of all is in orange (🟧).

| Stages and Tasks | Throughput (Mb/s) | Latency (µs) | Time (%) |
|--:|--:|--:|--:|
| 🟦 Radio - *receive* ($t^{\mathrm{Rx}}_{1}$) | 431.83 | 527.32 | 0.94 |
| **Stage 1** | 431.83 | 527.32 | 0.94 |
| Multiplier AGC - *imultiply* ($t^{\mathrm{Rx}}_{2}$) | 367.45 | 619.71 | 1.11 |
| 🟦 Synch. Freq. Coarse - *synchronize* ($t^{\mathrm{Rx}}_{3}$) | 841.32 | 270.66 | 0.48 |
| 🟦 Filter Matched - *filter* ($t^{\mathrm{Rx}}_{4}$) | 116.41 | 1956.08 | 3.49 |
| **Stage 2** | 80.00 | 2846.45 | 5.08 |
| 🟦 Synch. Timing - *synchronize* ($t^{\mathrm{Rx}}_{5}$) | 55.42 | 4108.52 | 7.34 |
| 🟥 **Stage 3** | 55.42 | 4108.52 | 7.34 |
| 🟦 Synch. Timing - *extract* ($t^{\mathrm{Rx}}_{6}$) | 281.83 | 807.97 | 1.44 |
| Multiplier AGC - *imultiply* ($t^{\mathrm{Rx}}_{7}$) | 685.51 | 332.18 | 0.59 |
| 🟦 Synch. Frame - *synchronize* ($t^{\mathrm{Rx}}_{8}$) | 159.41 | 1428.51 | 2.55 |
| **Stage 4** | 88.65 | 2568.66 | 4.58 |
| Scrambler Symbol - *descramble* ($t^{\mathrm{Rx}}_{9}$) | 1682.89 | 135.31 | 0.24 |
| 🟦 Synch. Freq. Fine L&R - *synchronize* ($t^{\mathrm{Rx}}_{10}$) | 1246.85 | 182.63 | 0.33 |
| Synch. Freq. Fine P/F - *synchronize* ($t^{\mathrm{Rx}}_{11}$) | 112.56 | 2022.98 | 3.61 |
| **Stage 5** | 97.27 | 2340.92 | 4.18 |
| Framer PLH - *remove* ($t^{\mathrm{Rx}}_{12}$) | 1008.60 | 225.77 | 0.40 |
| Noise Estimator - *estimate* ($t^{\mathrm{Rx}}_{13}$) | 550.06 | 413.98 | 0.74 |
| **Stage 6** | 355.94 | 639.75 | 1.14 |
| Modem PSK - *demodulate* ($t^{\mathrm{Rx}}_{14}$) | 40.47 | 5626.34 | 10.05 |
| Interleaver - *deinterleave* ($t^{\mathrm{Rx}}_{15}$) | 1347.25 | 169.02 | 0.30 |
| Decoder LDPC - *decode SIHO* ($t^{\mathrm{Rx}}_{16}$) | 164.21 | 1386.74 | 2.48 |
| Decoder BCH - *decode HIHO* ($t^{\mathrm{Rx}}_{17}$) | 6.92 | 32905.37 | 58.79 |
| Scrambler Binary - *descramble* ($t^{\mathrm{Rx}}_{18}$) | 91.11 | 2499.41 | 4.47 |
| 🟧 **Stage 7** | 5.35 | 42586.88 | 76.09 |
| 🟦 Sink Binary File - *send* ($t^{\mathrm{Rx}}_{19}$) | 1838.31 | 123.87 | 0.22 |
| **Stage 8** | 1838.31 | 123.87 | 0.22 |
| **Total** | 4.09 | 55742.37 | 99.57 |

![Fig. 11](figs/fig11.png)

**Fig. 11.** Comparison of the two pipeline implementations in the receiver (x86 target, MODCOD 2). (a) Data copy (stage throughput is 40 Mb/s). (b) Copy-less (stage throughput is 55 Mb/s).

**Table IV.** Throughputs depending on the selected DVB-S2 configuration.

| Configuration | Sequential x86 (Mb/s) | Sequential ARM (Mb/s) | Parallel x86 (Mb/s) | Parallel ARM (Mb/s) | Latency x86 (ms) | Latency ARM (ms) |
|---|--:|--:|--:|--:|--:|--:|
| MODCOD 1 | 3.4 | 1.0 | 37 | 19 | – | 37 |
| MODCOD 2 | 4.1 | 1.4 | 55 | 28 | 56 | 41 |
| MODCOD 3 | 4.0 | 1.1 | 80 | 42 | – | 51 |

### E. Comparison with State-of-the-Art

*a) gr-dvbs2rx:* As we said before, to the best of our knowledge, it is the faster open source implementation at the time of the writing of the paper. gr-dvbs2rx has been run on the same x86 target presented before (with the same compiler and options) and on the MODCOD 2. We ran the code without the radios, this way only the software part of the receiver is evaluated. First, a set of IQs have been generated from the emitter and written on a file. Then, the receiver has been executed on it. The set of IQs have been read from the same file. The evaluation has been made on error-free SNR zone. To make a fair comparison, we modified a little bit the source code of the receiver to remove “artificial blocks” that slowed down the throughput. The throttle block has been removed as well as some useless (and not optimized) blocks dedicated to the conversion of the IQs (from 8-bit fixed-point to 32-bit floating-point format). The source code modifications we made are available on a fork of the project<sup>3</sup>.

Tab. V presents the per block normalized throughputs of gr-dvbs2rx and of this work (considering the gr-dvbs2rx pipeline decomposition). For each GNU Radio block the tasks equivalence with our system is given. We measured an overall information throughput of 14.9 Mb/s. As GNU Radio pins each block to a thread, the throughput performance is driven by the slowest block (here *bch_decoder_bb*). gr-dvbs2rx uses 10 threads (same as the number of stages). If we applied the same decomposition without the duplication of the stage 7 our receiver will have been limited to the throughput of the BCH decoder (6.9 Mb/s). With the duplication technique the stage 7 is automatically dispatched on multiple threads and its throughput is approximately multiplied by the number of threads. This automatic transformation is not possible with the GNU Radio implementation. Moreover, still if we only consider the gr-dvbs2rx pipeline decomposition, our work will have been limited to the lowest sequential throughput which is 33.1 Mb/s (*symbol_sync_cc* block). Thanks to a finer decomposition into tasks (*symbol_sync_cc* $= t^{\mathrm{Rx}}_{4} + t^{\mathrm{Rx}}_{5} + t^{\mathrm{Rx}}_{6}$) our receiver is able to reach 55 Mb/s (see Tab. IV). As a result, the throughput of the proposed implementation is 3.7 times faster than gr-dvbs2rx.

*b) Grayver and Utter:* On a comparable CPU, we estimated that their work is able to double or even triple the throughput of our implementation. This is mainly due to new algorithmic improvements in the synchronization tasks. For instance, they were able to express more parallelism in the *Synchronizer Timing* task ($t^{\mathrm{Rx}}_{5}$). However, we also tried some aggressive optimizations in this task but we never succeeded to measure the same level of FER decoding performance. It could be interesting to check for any penalty in terms of decoding performance that may occur and to combine their optimizations with our DSEL. Unlike our work, their work focuses on a single DVB-S2 configuration (8-PSK, $N = 64800$ and $R = 1/2$) and a single architecture (x86). Their implementation looks like an hard-coded solution for the DVB-S2 standard while our goal is to provide generic methods and tools for SDR system implementations.

**Table V.** gr-dvbs2rx throughputs per pipeline stage compared with this work (error-free SNR zone, x86 target, MODCOD 2). Same color codes as in Table III.

| GNU Radio Stage | GNU Radio Block | Equi. ($t^{\mathrm{Rx}}_{\{i\}}$) | Throughput gr-dvbs2rx (Mb/s) | Throughput this work (Mb/s) |
|--:|--:|--:|--:|--:|
| 🟦 1 | *file_source* | 1 | 100.7 | 431.8 |
| 2 | *agc_cc* | 2 | 24.0 | 367.5 |
| 🟥 3 | *symbol_sync_cc* | 4-6 | 16.9 | 33.1 |
| 4 | *rotator_cc* | 7 | 96.1 | 685.5 |
| 🟦 5 | *plsync_cc* | 3,8-13 | 45.3 | 48.4 |
| 6 | *ldpc_decoder_cb* | 14-16 | 23.0 | 31.7 |
| 🟧 7 | *bch_decoder_bb* | 17 | 14.9 | 6.9 |
| 8 | *bbdescrambler_bb* | 18 | 225.8 | 91.1 |
| 9 | *bbdeheader_bb* | – | 252.5 | – |
| 🟦 10 | *file_sink* | 19 | 346.5 | 1838.3 |

## VI. Conclusion

In this article, we introduced a new DSEL designed to satisfy SDR needs in terms of expressiveness and performance on multicore processors. It allows the definition of stateful tasks, early exits and dynamic control. We evaluated it on micro-benchmarks and showed that its scheduling overhead is negligible for tasks longer than 4 $\mu$s. We evaluated a full software implementation of the DVB-S2 standard built with our DSEL and the AFF3CT library for tasks. This implementation is the fastest open source software solution on multicore CPUs. It matches satellite real time constraints (30 - 50 Mb/s), which demonstrates the relevance and efficiency of the DSEL. This is the consequence of two main factors: 1) the low overhead achieved by DSEL, 2) an efficient implementation of the pipeline technique, where one stage, parallelized, reaches saturation. In future works, we plan to integrate the parallel features of the DSEL with high level languages such as Python or MATLAB® typically used in the signal processing community, often less familiar with the C++ language. Moreover, automatic parallelization, tuning of pipelining stages, could be investigated. A profile-guided optimization, capturing task runtime, has been used to tune pipeline stages, for instance. A more automatic and integrated approach could be possible since the analysis of the task graph is dynamic.

## References

[1] M. Palkovic, P. Raghavan, M. Li, A. Dejonghe, L. Van der Perre, and F. Catthoor, “Future software-defined radio platforms and mapping flows,” *IEEE Signal Processing Magazine*, vol. 27, no. 2, pp. 22–33, Mar. 2010.

[2] M. Palkovic, J. Declerck, P. Avasare, M. Glassee, A. Dewilde, P. Raghavan, A. Dejonghe, and L. Van der Perre, “DART - a high level software-defined radio platform model for developing the run-time controller,” *Springer Journal of Signal Processing Systems (JSPS)*, vol. 69, pp. 317–327, Mar. 2012.

[3] ETSI, “3GPP - TS 38.212 - Multiplexing and channel coding (R. 15),” Aug. 2018. [Online]. Available: https://www.etsi.org/deliver/etsi_ts/138200_138299/138212/15.02.00_60/ts_138212v150200p.pdf

[4] P. Rost, C. J. Bernardos, A. D. Domenico, M. D. Girolamo, M. Lalam, A. Maeder, D. Sabella, and D. Wübben, “Cloud technologies for flexible 5G radio access networks,” *IEEE Communications Magazine*, vol. 52, no. 5, pp. 68–76, May 2014.

[5] J. Mitola, “Software radios: Survey, critical evaluation and future directions,” *IEEE Aerospace and Electronic Systems Magazine*, vol. 8, no. 4, pp. 25–36, Apr. 1993.

[6] R. Akeela and B. Dezfouli, “Software-defined radios: Architecture, state-of-the-art, and challenges,” *ACM Computer Communications*, vol. 128, pp. 106–125, 2018.

[7] P. Coulton and D. Carline, “An SDR inspired design for the FPGA implementation of 802.11a baseband system,” in *International Symposium on Consumer Electronics (ISCE)*. IEEE, Sep. 2004, pp. 470–475.

[8] K. Skey, J. Bradley, and K. Wagner, “A reuse approach for FPGA-based SDR waveforms,” in *Military Communications Conference (MILCOM)*. IEEE, Oct. 2006, pp. 1–7.

[9] P. Dutta, Y. Kuo, A. Ledeczi, T. Schmid, and P. Volgyesi, “Putting the software radio on a low-calorie diet,” in *Workshop on Hot Topics in Networks (HotNets)*. ACM, 2010.

[10] S. Shaik and S. Angadi, “Architecture and component selection for SDR applications,” *International Journal of Engineering Trends and Technology (IJETT)*, vol. 4, no. 4, pp. 691–694, 2013. [Online]. Available: http://www.ijettjournal.org/volume-4/issue-4/IJETT-V4I4P236.pdf

[11] M. R. Maheshwarappa, M. Bowyer, and C. P. Bridges, “Software defined radio (SDR) architecture to support multi-satellite communications,” in *Aerospace Conference (AeroConf)*. IEEE, Mar. 2015, pp. 1–10.

[12] R. Nivin, J. S. Rani, and P. Vidhya, “Design and hardware implementation of reconfigurable nano satellite communication system using FPGA based SDR for FM/FSK demodulation and BPSK modulation,” in *International Conference on Communication Systems and Networks (ComNet)*. IEEE, Jul. 2016, pp. 1–6.

[13] G. Kaur and V. Raj, “Multirate digital signal processing for software defined radio (SDR) technology,” in *International Conference on Emerging Trends in Engineering and Technology (ICETET)*. IEEE, Jul. 2008, pp. 110–115.

[14] A. Karlsson, J. Sohl, J. Wang, and D. Liu, “ePUMA: A unique memory access based parallel DSP processor for SDR and CR,” in *Global Conference on Signal and Information Processing (GlobalSIP)*. IEEE, Dec. 2013, pp. 1234–1237.

[15] D. R. N. Yoge and N. Chandrachoodan, “GPU implementation of a programmable turbo decoder for software defined radio applications,” in *International Conference on VLSI Design*. IEEE, Jan. 2012, pp. 149–154.

[16] S. Bang, C. Ahn, Y. Jin, S. Choi, J. Glossner, and S. Ahn, “Implementation of LTE system on an SDR platform using CUDA and UHD,” *Springer Journal of Analog Integrated Circuits and Signal Processing (AICSP)*, vol. 78, no. 3, p. 599, Mar. 2014.

[17] S. Meshram and N. Kolhare, “The advent software defined radio: FM receiver with RTL SDR and GNU radio,” in *International Conference on Smart Systems and Inventive Technology (ICSSIT)*. IEEE, Nov. 2019, pp. 230–235.

[18] E. Grayver and A. Utter, “Extreme software defined radio – GHz in real time,” in *Aerospace Conference (AeroConf)*. IEEE, Mar. 2020.

[19] J. Xianjun, C. Canfeng, P. Jääskeläinen, V. Guzma, and H. Berg, “A 122Mb/s turbo decoder using a mid-range GPU,” in *International Wireless Communications and Mobile Computing Conference (IWCMC)*. IEEE, Jul. 2013, pp. 1090–1094.

[20] R. Li, Y. Dou, J. Xu, X. Niu, and S. Ni, “An efficient parallel SOVA-based turbo decoder for software defined radio on GPU,” *IEICE Transactions on Fundamentals of Electronics, Communications and Computer Sciences*, vol. 97, no. 5, pp. 1027–1036, 2014.

[21] B. Le Gal, C. Jégo, and J. Crenne, “A high throughput efficient approach for decoding LDPC codes onto GPU devices,” *IEEE Embedded Systems Letters (ESL)*, vol. 6, no. 2, pp. 29–32, Jun. 2014.

[22] P. Giard, G. Sarkis, C. Leroux, C. Thibeault, and W. J. Gross, “Low-latency software polar decoders,” *Springer Journal of Signal Processing Systems (JSPS)*, vol. 90, pp. 761–775, Jul. 2016.

[23] S. Keskin and T. Kocak, “GPU accelerated gigabit level BCH and LDPC concatenated coding system,” in *High Performance Extreme Computing Conference (HPEC)*. IEEE, Sep. 2017, pp. 1–4.

[24] G. Sarkis, P. Giard, C. Thibeault, and W. J. Gross, “Autogenerating software polar decoders,” in *Global Conference on Signal and Information Processing (GlobalSIP)*. IEEE, Dec. 2014, pp. 6–10.

[25] B. Le Gal, C. Leroux, and C. Jégo, “Multi-Gb/s software decoding of polar codes,” *IEEE Transactions on Signal Processing (TSP)*, vol. 63, no. 2, pp. 349–359, Jan. 2015.

[26] A. Cassagne, B. Le Gal, C. Leroux, O. Aumage, and D. Barthou, “An efficient, portable and generic library for successive cancellation decoding of polar codes,” in *International Workshop on Languages and Compilers for Parallel Computing (LCPC)*. Springer, Sep. 2015.

[27] G. Sarkis, P. Giard, A. Vardy, C. Thibeault, and W. J. Gross, “Fast list decoders for polar codes,” *IEEE Journal on Selected Areas in Communications (JSAC)*, vol. 34, no. 2, pp. 318–328, Feb. 2016.

[28] A. Cassagne, T. Tonnellier, C. Leroux, B. Le Gal, O. Aumage, and D. Barthou, “Beyond Gbps turbo decoder on multi-core CPUs,” in *International Symposium on Turbo Codes and Iterative Information Processing (ISTC)*. IEEE, Sep. 2016, pp. 136–140.

[29] A. Cassagne, O. Aumage, C. Leroux, D. Barthou, and B. Le Gal, “Energy consumption analysis of software polar decoders on low power processors,” in *European Signal Processing Conference (EUSIPCO)*. IEEE, Aug. 2016, pp. 642–646.

[30] B. Le Gal and C. Jégo, “High-throughput multi-core LDPC decoders based on x86 processor,” *IEEE Transactions on Parallel and Distributed Systems (TPDS)*, vol. 27, no. 5, pp. 1373–1386, May 2016.

[31] ——, “Low-latency software LDPC decoders for x86 multi-core devices,” in *International Workshop on Signal Processing Systems (SiPS)*. IEEE, Oct. 2017, pp. 1–6.

[32] M. Léonardon, A. Cassagne, C. Leroux, C. Jégo, L.-P. Hamelin, and Y. Savaria, “Fast and flexible software polar list decoders,” *Springer Journal of Signal Processing Systems (JSPS)*, vol. 91, pp. 937–952, Jan. 2019.

[33] B. Le Gal and C. Jégo, “Low-latency and high-throughput software turbo decoders on multi-core architectures,” *Springer Annals of Telecommunications*, vol. 75, pp. 27–42, Aug. 2019.

[34] J. Dennis, “Data flow supercomputers,” *IEEE Computer*, vol. 13, no. 11, pp. 48–56, Nov. 1980.

[35] W. Ackerman, “Data flow languages,” *IEEE Computer*, vol. 15, pp. 15–25, Feb. 1982.

[36] E. A. Lee and D. G. Messerschmitt, “Static scheduling of synchronous data flow programs for digital signal processing,” *IEEE Transactions on Computers (TC)*, vol. C-36, no. 1, pp. 24–35, Jan. 1987.

[37] M. Engels, G. Bilsen, R. Lauwereins, and J. A. Peperstraete, “Cycle-static dataflow: Model and implementation,” in *Asilomar Conference on Signals, Systems, and Computers (ACSSC)*, vol. 1. IEEE, Oct. 1994, pp. 503–507.

[38] G. Bilsen, M. Engels, R. Lauwereins, and J. A. Peperstraete, “Cyclo-static data flow,” in *International Conference on Acoustics, Speech and Signal Processing (ICASSP)*, vol. 5. IEEE, May 1995, pp. 3255–3258.

[39] T. M. Parks, J. L. Pino, and E. A. Lee, “A comparison of synchronous and cycle-static dataflow,” in *Asilomar Conference on Signals, Systems, and Computers (ACSSC)*, vol. 1. IEEE, Oct. 1995, pp. 204–210.

[40] I. Buck, T. Foley, D. Horn, J. Sugerman, K. Fatahalian, M. Houston, and P. Hanrahan, “Brook for GPUs: Stream computing on graphics hardware,” *ACM Transactions on Graphics (TOG)*, vol. 23, no. 3, pp. 777–786, Aug. 2004.

[41] S. Amarasinghe, M. l. Gordon, M. Karczmarek, J. Lin, D. Maze, R. M. Rabbah, and W. Thies, “Language and compiler design for streaming applications,” *Springer International Journal of Parallel Programming (IJPP)*, vol. 2, no. 33, pp. 261–278, Jun. 2005.

[42] S.-W. Liao, Z. Du, G. Wu, and G.-Y. Lueh, “Data and computation transformations for brook streaming applications on multiprocessors,” in *International Symposium on Code Generation and Optimization (CGO)*. IEEE, Mar. 2006, pp. 207–219.

[43] D. Black-Schaffer and W. J. Dally, “Block-parallel programming for real-time embedded applications,” in *International Conference on Parallel Processing (ICPP)*. IEEE, Sep. 2010, pp. 297–306.

[44] C. Glitia, P. Dumont, and P. Boulet, “Array-OL with delays, a domain specific specification language for multidimensional intensive signal processing,” *Springer Multidimensional Systems and Signal Processing*, no. 21, pp. 105–131, Mar. 2010.

[45] W. Thies and S. Amarasinghe, “An empirical characterization of stream programs and its implications for language and compiler design,” in *International Conference on Parallel Architectures and Compilation Techniques (PACT)*. ACM/IEEE, Sep. 2010, pp. 365–376.

[46] P. De Oliveira Castro, S. Louise, and D. Barthou, “DSL stream programming on multicore architectures,” in *Programming Multi-core and Many-core Computing Systems*. John Wiley and Sons, 2017, ch. 7.

[47] M. Dardaillon, K. Marquet, T. Risset, J. Martin, and H.-P. Charles, “A new compilation flow for software-defined radio applications on heterogeneous MPSoCs,” *ACM Transactions on Architecture and Code Optimization (TACO)*, vol. 13, no. 2, Jun. 2016.

[48] K. Tan, H. Liu, J. Zhang, Y. Zhang, J. Fang, and G. M. Voelker, “Sora: High-performance software radio using general-purpose multi-core processors,” *ACM Communications*, vol. 54, no. 1, p. 99–107, Jan. 2011.

[49] R. Li, Y. Dou, J. Zhou, L. Deng, and S. Wang, “Cusora: Real-time software radio using multi-core graphics processing unit,” *Elsevier Journal of Systems Architecture (JSA)*, vol. 60, no. 3, pp. 280–292, 2014. [Online]. Available: https://www.sciencedirect.com/science/article/pii/S1383762113002002

[50] T. Hussain, M. Khan, M. U. Rehman, W. Akram, K. Anayat, A. Arshad, A. Akbar, and A. Habib, “A high performance software defined radio system architecture and development environment for a wide range of applications,” in *International Conference on Computing, Mathematics and Engineering Technologies (iCoMET)*. IEEE, March 2018, pp. 1–5.

[51] T. Rondeau, J. Blum, J. Corgan, S. Koslowski, E. Blossom, M. Müller, T. O’Shea, B. Reynwar, M. Dickens, A. Rode, R. Economos, M. Braun *et al.* (2006) GNURadio: the free and open software radio ecosystem. [Online]. Available: https://github.com/gnuradio/gnuradio

[52] B. Bloessl, M. Müller, and M. Hollick, “Benchmarking and profiling the GNU radio scheduler,” in *GNU Radio Conference (GRCon)*, vol. 4, no. 1, 2019. [Online]. Available: https://pubs.gnuradio.org/index.php/grcon/article/view/64

[53] M. Müller, “How to evolve the GNU radio scheduler - embracing and breaking legacy,” in *Free and Open Source Software Developers’ European Meeting (FOSDEM)*, Feb. 2020. [Online]. Available: https://archive.fosdem.org/2020/schedule/event/fsr_how_to_evolve_the_gnu_radio_scheduler/

[54] pabr. (2016) leansdr: Lightweight, portable software-defined radio. [Online]. Available: https://github.com/pabr/leansdr

[55] W. Ryan and S. Lin, *Channel Codes: Classical and Modern*. Cambridge University Press, Sep. 2009.

[56] I. Freire, R. Economos, and A. Inan. (2022) gr-dvbs2rx: GNU radio extensions for the DVB-S2 and DVB-T2 standards. [Online]. Available: https://github.com/igorauad/gr-dvbs2rx

[57] F. Broquedis, J. Clet-Ortega, S. Moreaud, N. Furmento, B. Goglin, G. Mercier, S. Thibault, and R. Namyst, “hwloc: A generic framework for managing hardware affinities in HPC applications,” in *Euromicro Conference on Parallel, Distributed and Network-based Processing (PDP)*. IEEE, Feb. 2010, pp. 180–186.

[58] ETSI, “EN 302 307 - digital video broadcasting (DVB); second generation framing structure, channel coding and modulation systems for broadcasting, interactive services, news gathering and other broadband satellite applications (DVB-S2),” Mar. 2005. [Online]. Available: https://www.etsi.org/deliver/etsi_en/302300_302399/302307/01.02.01_60/en_302307v010201p.pdf

[59] A. Cassagne, O. Hartmann, M. Léonardon, K. He, C. Leroux, R. Tajan, O. Aumage, D. Barthou, T. Tonnellier, V. Pignoly, B. Le Gal, and C. Jégo, “AFF3CT: A fast forward error correction toolbox!” *Elsevier SoftwareX*, vol. 10, p. 100345, Oct. 2019.

[60] A. Cassagne, O. Aumage, D. Barthou, C. Leroux, and C. Jégo, “MIPP: A portable C++ SIMD wrapper and its use for error correction coding in 5G standard,” in *Workshop on Programming Models for SIMD/Vector Processing (WPMVP)*. Vösendorf/Wien, Austria: ACM, Feb. 2018.

## Footnotes

<sup>1</sup> USRP N320: https://www.ettus.com/all-products/usrp-n320/.  
<sup>2</sup> DVB-S2 digital transceiver repository: https://github.com/aff3ct/dvbs2.  
<sup>3</sup> gr-dvbs2rx fork (thr_benchmark branch): https://github.com/kouchy/gr-dvbs2rx/
