# Capstone, spoken version

This is how you might describe the project to an interviewer. Say only what you really built and measured.

## In thirty seconds

I built an operations assistant as a personal project. It answers questions from the Kubernetes documentation and from team runbooks that I made up, with citations. It only shows each person what they are allowed to read. It can propose changes to a simulated cluster, but nothing runs until a second person approves. I evaluate it before release, watch it after release, and I tried to break it.

## The problem

Engineers lose time searching, and small changes wait for an expert. A chat bot alone is not enough. A risk owner wants to know what it gets wrong, what it can never do, and how you would find out.

## The design, in words

A request arrives with a login token. The service decides who you are from that token, never from the text you typed. Search only looks at documents you may read, and only at the version your cluster runs. The model writes an answer with quotes, or says it does not know.

If you ask for a change, the agent prepares a proposal. A second person sees exactly what will happen. Separate code then runs it once. The model has no way to run it alone.

Every request leaves a trace, a cost record and a release number, so I can find out what happened and go back.

## How to talk about results

Give the number, the size of the test and the limit together. For example, say what share passed, on how many cases, on which machine, and what the cases did not cover. If a change did not help, say so. Interviewers trust that more than a perfect story.

## The honest limits

The traffic is not real. The cluster is simulated. My leak tests find copied text better than reworded text. An attack that failed yesterday may work with other words tomorrow. The strongest protection is in the code around the model, not in the prompt.

## Practise these out loud

- Why is there a second person, and when would you remove them?
- What happens if the server restarts while a change is waiting?
- How do you know nothing leaks, and how sure are you?
- What would you do in your first week if this went to a real team?
